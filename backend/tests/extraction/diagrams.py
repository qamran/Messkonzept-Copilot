"""Shared helpers for the MKC-26 tests (diagram reading with the operator's legend).

Every guessed name of the vision reply and of `read_diagram`'s result lives here, so a
coordinator ruling on a name changes one place.

The synthetic catalogue follows the real Berlin layout (Stromnetz Berlin, "Messkonzepte",
September 2026, read once on 30.11.2026): page 3 holds the legend under the heading
`Bezeichnungen`, the label at x = 56.6 pt and its wording at x = 85 pt, 13 pt apart, closed
by the line `Bei mehreren Messeinrichtungen ...`. Only label and wording pairs are copied (the
facts), never prose. Concept pages follow `tests/extraction/synthetic.py`: a heading
`<number> <title>`, the sidebar at x = 461 pt, diagram labels, then the footnotes. The
inverter (WR) has no letter and is not in the legend; on most Berlin pages its symbol carries
the marker `*2` and footnote `*2)` names "Wechselrichter".
"""

import base64
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Approval, Draft, Item, Operator, Run, SourceDocument
from mkc.harness.blobs import PREFIX
from mkc.harness.tools import ToolEnv, ToolRegistry, ToolResult
from mkc.models.client import CallTrace, ModelClient
from mkc.models.types import Provider, ToolCall
from tests.extraction.conftest import A4, Box, MemoryStore, Text, layout_pdf
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import config
from tests.models.fakes import FakeChatModel, ai

BERLIN = "stromnetz-berlin"
SACHSEN = "sachsennetze"
BBOX = (60.0, 60.0, 455.0, 760.0)  # a concept page's main column, as the segmenter gives it
DPI = 100

# --- the legend page (Berlin p. 3 in the real catalogue) ---------------------------------

LEGEND = [
    ("Z1", "Messeinrichtungen zur Erfassung der Einspeisung/Entnahme"),
    ("Z2", "Messeinrichtungen zur Erfassung der Erzeugung"),
    ("Z3", "Messeinrichtungen zur Erfassung von abzugrenzenden Energiemengen"),
    ("vZ", "virtuelle Messeinrichtungen"),
    ("Zsv", "Messeinrichtungen fuer steuerbare Verbrauchseinrichtung"),
    ("Z", "Messeinrichtungen zur Erfassung von sonstigen Verbraeuchen"),
    ("ZQ", "Messeinrichtungen fuer Sonderzwecke"),  # synthetic: a meter with no code of ours
    ("S", "Energieflussrichtungssensor"),
    ("SE", "Steuereinheit fuer steuerbare Verbrauchseinrichtung"),
    ("SV", "steuerbare Verbrauchseinrichtung"),
    ("G", "Generator (Erzeugungsanlage)"),
    ("B", "Batteriespeicher"),
    ("LBS", "Code des Lokationsbuendels"),
]
LEGEND_PAGE = 2  # cover first; the real catalogue has it on page 3


def legend_page(entries: Sequence[tuple[str, str]] = LEGEND) -> list[Text | Box]:
    items: list[Text | Box] = [
        Text(56.6, 290, "Bezeichnungen", 12),
        Text(56.6, 320, "Messeinrichtungen und weitere Equipments werden in den", 10.6),
        Text(56.6, 333, "nachfolgenden Beschreibungen wie folgt gekennzeichnet:", 10.6),
    ]
    top = 360.0
    for label, wording in entries:
        items += [Text(56.6, top, label, 10.6), Text(85.0, top, wording, 10.6)]
        top += 13.0
    items += [
        Text(56.6, top + 13, "Bei mehreren Messeinrichtungen oder Equipments wird die", 10.6),
        Text(56.6, top + 26, "Bezeichnung alphabetisch ergaenzt (Z2a, Z2b)", 10.6),
        Text(56.6, top + 60, "Messtechnik", 12),
    ]
    return items


# --- concept pages -------------------------------------------------------------------------

WR_FOOTNOTE = "*2) Bei KWK-Anlagen kann i. d. R. auf Wechselrichter verzichtet werden"


def concept_page(
    number: str,
    title: str,
    diagram: Sequence[str],
    footnotes: Sequence[str],
    extra: Sequence[str] = (),
) -> list[Text | Box]:
    """A concept page: heading, sidebar, `Anwendung`, the diagram's text labels inside a frame
    (one per line from 300 pt), `extra` lines under the applications, then the footnotes."""
    items: list[Text | Box] = [
        Text(72, 72, f"{number} {title}", 10),
        Text(461, 72, "Messkonzepte", 8),
        Text(72, 96, "Anwendung:", 10),
        Text(72, 110, "- PV-Anlagen", 10),
        Text(461, 110, "Seite/Umfang", 8),
    ]
    items += [Text(72, 124 + 14 * i, line, 10) for i, line in enumerate(extra)]
    items.append(Box(150, 290, 400, 560))
    items += [Text(160, 300 + 20 * i, lab, 9) for i, lab in enumerate(diagram)]
    items += [Text(72, 700 + 14 * i, note, 9) for i, note in enumerate(footnotes)]
    return items


PV_PAGE = 3  # concept 3: Z1, Z2, G, the inverter with marker *2, footnote *2) Wechselrichter
PLAIN_PAGE = 4  # concept 12: one meter; no marker, no footnote naming an inverter
TWO_WR_PAGE = 5  # concept 3.3: two inverter symbols, each with marker *2

PAGES: dict[int, tuple[str, str, list[str], list[str]]] = {
    PV_PAGE: (
        "3",
        "Ueberschusseinspeisung mit Erzeugungsmessung",
        ["Verteilungsnetz", "Z 1", "Z 2", "G", "*2"],
        ["*1) Der Anschluss weiterer Erzeugungsanlagen ist parallel moeglich.", WR_FOOTNOTE],
    ),
    PLAIN_PAGE: (
        "12",
        "Verbrauch mit einer Messlokation (Standard)",
        ["Verteilungsnetz", "Z 1"],
        ["*1) Messung nach Vorgabe des Netzbetreibers"],
    ),
    TWO_WR_PAGE: (
        "3.3",
        "Ueberschusseinspeisung mit Erzeugungsmessung und Speicher",
        ["Verteilungsnetz", "Z 1", "Z 2", "G", "B", "*2", "*2"],
        ["*1) Die Beladung erfolgt aus den Erzeugungsanlagen.", WR_FOOTNOTE],
    ),
}


def catalogue_pdf(
    legend: Sequence[tuple[str, str]] | None = LEGEND, *, pv_extra: Sequence[str] = ()
) -> bytes:
    """Cover, legend (left out with `legend=None`), then concepts 3, 12 and 3.3 on pages
    3, 4 and 5 (2, 3 and 4 without a legend)."""
    pages: list[list[Text | Box]] = [[Text(72, 72, "Netz Musterstadt GmbH Messkonzepte", 14)]]
    if legend is not None:
        pages.append(legend_page(legend))
    for page in (PV_PAGE, PLAIN_PAGE, TWO_WR_PAGE):
        number, title, diagram, notes = PAGES[page]
        extra = pv_extra if page == PV_PAGE else ()
        pages.append(concept_page(number, title, diagram, notes, extra))
    return layout_pdf(pages, A4)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def png_ref(pdf: bytes, page: int, dpi: int = DPI, bbox: tuple[float, ...] = BBOX) -> str:
    """The ref `render_region` gives for this region (the store keys by content)."""
    from mkc.extraction.render import render_region

    return PREFIX + sha(render_region(pdf, page, bbox, dpi).png)  # type: ignore[arg-type]


# --- the vision reply (pinned shape, assumption) -------------------------------------------


def meter(label: str, purpose: str, directions: list[str], upstream: str | None) -> dict[str, Any]:
    return {"label": label, "purpose": purpose, "directions": directions, "upstream": upstream}


def device(
    kind: str, attached_to: str, *, label: str | None = None, marker: str | None = None
) -> dict[str, Any]:
    """A component as the model reads it: `label` as printed (None for an unlabelled symbol),
    `marker` the footnote marker next to it (`*2`), or None."""
    return {"kind": kind, "label": label, "marker": marker, "attached_to": attached_to}


Z1 = meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"], None)
Z2 = meter("Z2", "Erzeugung", ["Einspeisung"], "Z1")
G = device("G", "Z2", label="G")
WR = device("WR", "Z2", marker="*2")


def reading(
    meters: list[dict[str, Any]] | None = None, components: list[dict[str, Any]] | None = None
) -> str:
    """A vision reply as JSON text; the default is the correct read of concept 3."""
    return json.dumps(
        {
            "meters": [Z1, Z2] if meters is None else meters,
            "components": [G, WR] if components is None else components,
        }
    )


# --- database rows -------------------------------------------------------------------------


def clean(engine: Engine) -> None:
    """Empty the harness tables (the extraction `engine` fixture empties only its own)."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "truncate run_log, turn, approval, draft, item, run, tool_cache"
                " restart identity cascade"
            )
        )


def add_document(session: Session, operator_id: str, pdf: bytes, edition: int = 1) -> str:
    """The operator and source-document rows for `pdf`; returns its hash."""
    if session.get(Operator, operator_id) is None:
        session.add(
            Operator(
                id=operator_id,
                name=f"{operator_id} (test)",
                voltage_level="NS",
                url=f"https://{operator_id}.example/m.pdf",
                edition=edition,
            )
        )
        session.flush()
    digest = sha(pdf)
    session.add(
        SourceDocument(
            operator_id=operator_id,
            edition=edition,
            page_count=5,
            url=f"https://{operator_id}.example/m.pdf",
            sha256=digest,
            fetched_at=datetime.now(UTC),
        )
    )
    session.flush()
    return digest


def task(operator_id: str, page: int) -> dict[str, Any]:
    """An item task as `mkc run start` queues it (`cli.py`)."""
    number = PAGES[page][0] if page in PAGES else str(page)
    return {
        "operator_id": operator_id,
        "edition": 1,
        "page": page,
        "bbox": list(BBOX),
        "number_hint": number,
    }


def add_item(
    session: Session,
    run_id: int,
    digest: str,
    operator_id: str,
    page: int,
    state: str = "running",
    concept_key: str | None = None,
) -> Item:
    item = Item(
        run_id=run_id,
        concept_key=concept_key or task(operator_id, page)["number_hint"],
        document_hash=digest,
        task=task(operator_id, page),
        state=state,
    )
    session.add(item)
    session.flush()
    return item


def add_run(session: Session, state: str = "running") -> int:
    run = Run(state=state)
    session.add(run)
    session.flush()
    return run.id


def add_decided_draft(
    session: Session,
    run_id: int,
    digest: str,
    operator_id: str,
    state: str,
    title: str,
    label: str,
    body_operator: str | None = None,
) -> None:
    """An item in `state` with a saved draft and its approval row. The draft's meters carry
    `label` (Z1 renamed) so a test can see whether this draft reached a prompt."""
    item = add_item(session, run_id, digest, operator_id, PV_PAGE, state=state, concept_key=title)
    body = valid_draft(title)
    body["operator"] = body_operator or operator_id
    body["meters"][0]["label"] = label
    body["meters"][1]["upstream"] = label
    draft = Draft(document_hash=digest, concept_key=title, item_id=item.id, body=body)
    session.add(draft)
    session.flush()
    session.add(Approval(draft_id=draft.id, item_id=item.id))
    session.flush()


# --- the tool, with a fake vision model ----------------------------------------------------


def vision_client(model: FakeChatModel, traces: list[CallTrace]) -> ModelClient:
    def factory(provider: Provider, name: str, timeout: float) -> FakeChatModel:
        return model

    return ModelClient(config(), factory, mode="live", tracers=[traces.append])


def vision_model(*replies: str) -> FakeChatModel:
    return FakeChatModel(responses=[ai(r) for r in replies] or [ai("unused")])


@dataclass
class Bench:
    """One document in the store and the database, and the registry with the real tools."""

    sessions: sessionmaker[Session]
    store: MemoryStore
    pdf: bytes
    model: FakeChatModel
    traces: list[CallTrace] = field(default_factory=list)
    registry: ToolRegistry | None = None
    run_id: int = 0
    digest: str = ""

    def item_env(self, page: int = PV_PAGE, operator_id: str = BERLIN) -> ToolEnv:
        with self.sessions.begin() as session:
            item = add_item(session, self.run_id, self.digest, operator_id, page)
            return ToolEnv(self.run_id, item.id, self.digest, item.concept_key, step=1)

    def call(self, env: ToolEnv, name: str, **args: Any) -> ToolResult:
        assert self.registry is not None
        return self.registry.execute(ToolCall(id=f"{name}-1", name=name, args=args), "item", env)

    def render(self, env: ToolEnv, page: int, dpi: int = DPI) -> str:
        result = self.call(env, "render_region", page=page, bbox=list(BBOX), dpi=dpi)
        assert result.ok, result
        ref = result.data["image_ref"]
        assert ref == png_ref(self.pdf, page, dpi)
        return str(ref)

    def read(self, page: int = PV_PAGE, env: ToolEnv | None = None) -> ToolResult:
        """Render the page's region in an item of its own, then `read_diagram` on it."""
        env = env or self.item_env(page)
        return self.call(env, "read_diagram", image_ref=self.render(env, page))


def bench(
    sessions: sessionmaker[Session],
    model: FakeChatModel,
    pdf: bytes | None = None,
    operator_id: str = BERLIN,
    *,
    with_vision: bool = True,
) -> Bench:
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    pdf = catalogue_pdf() if pdf is None else pdf
    store = MemoryStore()
    store.put(pdf)
    b = Bench(sessions, store, pdf, model)
    with sessions.begin() as session:
        b.digest = add_document(session, operator_id, pdf)
        b.run_id = add_run(session)
    if with_vision:
        ops = DocumentOps(sessions, store, vision=vision_client(model, b.traces))  # type: ignore[call-arg]
    else:
        ops = DocumentOps(sessions, store)
    b.registry = default_registry(sessions=sessions, documents=ops)
    return b


# --- what the model was sent ----------------------------------------------------------------


def text_of(message: BaseMessage) -> str:
    if isinstance(message.content, str):
        return message.content
    parts = []
    for block in message.content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text", "")))
    return "\n".join(parts)


def system_text(messages: list[BaseMessage]) -> str:
    return "\n".join(text_of(m) for m in messages if isinstance(m, SystemMessage))


def user_text(messages: list[BaseMessage]) -> str:
    return "\n".join(text_of(m) for m in messages if isinstance(m, HumanMessage))


def images_sent(messages: list[BaseMessage]) -> list[bytes]:
    found: list[bytes] = []
    for message in messages:
        if isinstance(message.content, list):
            for block in message.content:
                if isinstance(block, dict) and block.get("type") == "image":
                    found.append(base64.b64decode(block["base64"]))
    return found


def between(text_: str, open_tag: str, close_tag: str) -> str:
    """The text inside the first `open_tag ... close_tag` pair ('' if there is none)."""
    start = text_.find(open_tag)
    end = text_.find(close_tag, start + 1)
    return "" if start < 0 or end < 0 else text_[start + len(open_tag) : end]


def codes(result: ToolResult) -> list[str]:
    """The finding codes of an `ok` `read_diagram` result."""
    assert result.ok, result
    return [f["code"] for f in result.data["findings"]]


def findings_with(result: ToolResult, code: str) -> list[str]:
    """The findings of one code, each as JSON text (field names other than `code` are open)."""
    assert result.ok, result
    return [json.dumps(f, ensure_ascii=False) for f in result.data["findings"] if f["code"] == code]


PNG_MAGIC = b"\x89PNG"


def pngs(store: MemoryStore) -> set[str]:
    return {ref for ref, data in store.data.items() if data.startswith(PNG_MAGIC)}
