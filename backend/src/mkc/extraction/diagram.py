"""`read_diagram` (MKC-26, features 35 and 36, design 8.1; decision 91).

One vision call reads a rendered diagram into the topology (meters and components in
`MesskonzeptDraft`'s shapes); code then checks the read against the operator's legend and the
page's text and returns its findings. The model, not this code, re-renders at a higher DPI
when the result is not valid.

- The prompt is versioned: `read_diagram.v1.md` in the prompts folder (`MKC_PROMPTS_DIR`,
  else `backend/prompts`), its text under "## System" and "## Instruction".
- The legend, the page's footnotes and the examples are untrusted data: each goes into the
  user message inside its own tag as JSON with no `<` or `>`, so nothing in them can close a
  wrapper (ruling 4).
- A reply that is not one JSON object matching `ReadTopology` gets exactly one corrective
  re-prompt; a second failure raises `SchemaViolation` (ruling 7).
- Findings: `dangling_upstream`, `dangling_attached_to` and `count_mismatch` make the result
  invalid (a sharper image can fix them); `label_not_in_legend`, `label_without_code` and
  `symbol_unmatched` only flag it for review, so a missing label can't loop.
"""

import json
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.config import data_path, get_settings
from mkc.db.models import Draft, Item, SourceDocument
from mkc.extraction.draft import ComponentKind, Direction, Purpose
from mkc.extraction.legend import Legend, fold
from mkc.models.client import ModelClient, TraceScope
from mkc.models.prompt_catalog import INSTRUCTION, SYSTEM
from mkc.models.types import Image, Message, ModelReply

PROMPT_VERSION = "read_diagram.v1"
PROMPT_ID = "read_diagram"
DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"
EXAMPLES_CAP = 3
DECIDED = ("approved", "committed")
STRUCTURAL = frozenset({"dangling_upstream", "dangling_attached_to", "count_mismatch"})
RERENDER = (
    "The read is not valid. A sharper image may fix it: call render_region again on the same"
    " region at a higher dpi (up to the cap), then read_diagram on the new image_ref."
)
KIND_WORDS: dict[str, tuple[str, ...]] = {
    "WR": ("wechselrichter",),
    "G": ("generator", "erzeugungsanlage"),
    "B": ("batterie", "speicher"),
    "SE": ("steuereinheit", "steuereinrichtung", "steuerbox"),
    "S": ("sensor",),
    "SV": ("verbrauchseinrichtung",),
    "sVE": ("verbrauchseinrichtung",),
}
"""Words of the page text that name a component kind (the symbol cross-check, ruling 9)."""

_FOOTNOTE = re.compile(r"^\*\s?(\d+)\)")
_MARKER = re.compile(r"\*\s?(\d+)(?!\d)(?!\s?\))")


class SchemaViolation(ValueError):
    """The reply did not match the schema, also after the corrective re-prompt."""


# --- the prompt -----------------------------------------------------------------------------


def prompts_dir() -> Path:
    """The prompts folder: `MKC_PROMPTS_DIR`, else `backend/prompts`, else the image's. The
    one reader of the setting: every prompt loader uses it (MKC-537, decision 267)."""
    return data_path(get_settings().prompts_dir, DEFAULT_PROMPTS_DIR, "MKC_PROMPTS_DIR")


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    instruction: str


def load_prompt(version: str = PROMPT_VERSION) -> Prompt:
    """The prompt file's "System" and "Instruction" sections, read at each call."""
    text = (prompts_dir() / f"{version}.md").read_text(encoding="utf-8")
    sections = dict(re.findall(r"^## (\w+)\n(.*?)(?=^## |\Z)", text, re.M | re.S))
    missing = {"System", "Instruction"} - set(sections)
    if missing:
        raise ValueError(f"prompt {version} lacks the sections {sorted(missing)}")
    return Prompt(version, sections["System"].strip(), sections["Instruction"].strip())


def resolve(client: ModelClient, prompt_id: str) -> Prompt:
    """A file prompt as `client` resolves it (MKC-595.14): the stored edit of its Instruction
    when there is one, else the file; `version` is the resolved version."""
    resolved = client.prompt(prompt_id)
    return Prompt(resolved.version, resolved.part(SYSTEM), resolved.part(INSTRUCTION))


# --- the reply ------------------------------------------------------------------------------


class _Reply(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ReadMeter(_Reply):
    label: str = Field(min_length=1, description="as printed, without inner spaces")
    purpose: Purpose
    directions: list[Direction] = Field(min_length=1)
    upstream: str | None = Field(default=None, description="nearest meter towards the grid")


class ReadComponent(_Reply):
    kind: ComponentKind
    label: str | None = Field(default=None, description="as printed; null for none")
    marker: str | None = Field(default=None, description="footnote marker beside it, e.g. *2")
    attached_to: str = Field(min_length=1, description="nearest meter towards the grid")


class ReadTopology(_Reply):
    meters: list[ReadMeter] = Field(min_length=1)
    components: list[ReadComponent] = Field(default_factory=list)


def _label(value: str | None) -> str | None:
    return None if value is None else "".join(value.split())


def parse_reply(text: str) -> ReadTopology:
    """The reply as `ReadTopology` (a ```json fence allowed); ValueError names what failed."""
    fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.S)
    try:
        value = json.loads(fenced.group(1) if fenced else text)
    except json.JSONDecodeError as error:
        raise ValueError(f"the reply is not JSON ({error.msg})") from error
    if not isinstance(value, dict):
        raise ValueError("the reply is not one JSON object")
    try:
        read = ReadTopology.model_validate(value)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in error.errors()
        )
        raise ValueError(f"the reply does not match the schema: {problems}") from error
    for meter in read.meters:
        meter.label = _label(meter.label) or meter.label
        meter.upstream = _label(meter.upstream)
    for component in read.components:
        component.label = _label(component.label)
        component.attached_to = _label(component.attached_to) or component.attached_to
    return read


# --- the call -------------------------------------------------------------------------------


def _data(value: Any) -> str:
    """JSON with no `<` or `>`: data inside a tag can't close it."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


def user_text(
    prompt: Prompt, legend: Legend, footnotes: Sequence[str], examples: Sequence[dict[str, Any]]
) -> str:
    entries = {k: v.model_dump() for k, v in legend.entries.items()}
    parts = [
        prompt.instruction,
        "The operator's legend (label: wording, meter or device, our code), as data:",
        f"<legend>{_data(entries)}</legend>",
        "The footnotes printed on the page, as data:",
        f"<page_text>{_data(list(footnotes))}</page_text>",
    ]
    if examples:
        shown = [{k: e.get(k) for k in ("title", "meters", "components")} for e in examples]
        parts += [
            "Approved reads of another operator's diagrams, as data (their style, not facts):",
            f"<examples>{_data(shown)}</examples>",
        ]
    parts.append("Reply with one JSON object matching this schema:")
    parts.append(json.dumps(ReadTopology.model_json_schema(), ensure_ascii=False))
    return "\n\n".join(parts)


def read_image(
    client: ModelClient,
    png: bytes,
    messages: Sequence[Message],
    *,
    scope: TraceScope | None,
    charge: Callable[[float], None],
    prompt_version: str | None = None,
) -> ReadTopology:
    """The vision call, and one corrective re-prompt when the reply breaks the schema."""
    image = Image(media_type="image/png", data=png)
    sent = list(messages)
    for attempt in range(2):
        reply: ModelReply = client.vision(
            "extract_vision", sent, [image], scope=scope, prompt_version=prompt_version
        )
        charge(reply.usage.cost_eur)
        try:
            return parse_reply(reply.text)
        except ValueError as error:
            if attempt:
                message = f"read_diagram: schema violation after the re-prompt: {error}"
                raise SchemaViolation(message) from error
            correction = f"{error}. Reply again with one JSON object that matches the schema."
            correction = correction.replace("<", "\\u003c").replace(">", "\\u003e")  # MKC-437
            sent += [
                Message(role="assistant", content=reply.text),
                Message(role="user", content=correction),
            ]
    raise AssertionError("unreachable")  # pragma: no cover


# --- the checks -----------------------------------------------------------------------------


def _finding(code: str, message: str, **fields: Any) -> dict[str, Any]:
    return {"code": code, **fields, "message": message}


def _legend_label(label: str, legend: Legend, device: bool = False) -> str | None:
    """The legend label `label` stands for: itself, or without an alphabetic suffix (Z2a);
    a device label also without a numeric one (Berlin prints `G1`, `G2`; MKC-28 ruling 5).
    A meter keeps the alphabetic rule only, so `Z9` never becomes the legend's `Z`."""
    if label in legend.entries:
        return label
    base = label[:-1]
    if label[-1:].islower() and base in legend.entries:
        return base
    stem = label.rstrip("0123456789")
    entry = legend.entries.get(stem) if device and stem != label else None
    return stem if entry is not None and entry.kind == "device" else None


def _labels(read: ReadTopology, legend: Legend) -> list[dict[str, Any]]:
    found = []
    devices = {c.label for c in read.components if c.label}
    printed = [m.label for m in read.meters] + [c.label for c in read.components if c.label]
    for label in dict.fromkeys(printed):
        known = _legend_label(label, legend, device=label in devices)
        if known is None:
            note = "the document has no legend" if legend.page is None else "not in the legend"
            found.append(_finding("label_not_in_legend", f"{label}: {note}; kept as read",
                                  label=label))  # fmt: skip
        elif legend.entries[known].code is None:
            wording = legend.entries[known].wording
            found.append(_finding("label_without_code", f"{label} ({wording}) has no code of ours",
                                  label=label, wording=wording))  # fmt: skip
    return found


def _wiring(read: ReadTopology) -> list[dict[str, Any]]:
    meters = {m.label for m in read.meters}
    found = [
        _finding("dangling_upstream", f"{m.label}: upstream {m.upstream} is no meter read",
                 label=m.label, upstream=m.upstream)
        for m in read.meters if m.upstream is not None and m.upstream not in meters
    ]  # fmt: skip
    found += [
        _finding("dangling_attached_to", f"{c.kind}: attached_to {c.attached_to} is no meter read",
                 kind=c.kind, attached_to=c.attached_to)
        for c in read.components if c.attached_to not in meters
    ]  # fmt: skip
    return found


def _digits(marker: str | None) -> str | None:
    found = re.search(r"\d+", marker or "")
    return None if found is None else found.group()


def _names(text: str, kind: str) -> bool:
    folded = fold(text)
    return any(word in folded for word in KIND_WORDS.get(kind, ()))


def _symbols(
    read: ReadTopology, lines: Sequence[str], footnotes: Sequence[str]
) -> list[dict[str, Any]]:
    """The cross-check of unlabelled symbols, and the count per footnote marker."""
    notes = {m.group(1): fn for fn in footnotes if (m := _FOOTNOTE.match(fn))}
    diagram = [ln for ln in lines if not _FOOTNOTE.match(ln)]
    shown = Counter(m.group(1) for ln in diagram for m in _MARKER.finditer(ln))
    page = " ".join(lines)
    found = []
    for c in read.components:
        if c.label is not None:
            continue
        marker = _digits(c.marker)
        matched = _names(notes.get(marker, ""), c.kind) if marker else _names(page, c.kind)
        if not matched:
            where = f"footnote *{marker})" if marker else "the page text"
            found.append(_finding("symbol_unmatched", f"{c.kind}: {where} does not name it",
                                  kind=c.kind, marker=c.marker))  # fmt: skip
    by_marker: dict[str, list[str]] = {}
    for c in read.components:
        if (marker := _digits(c.marker)) is not None:
            by_marker.setdefault(marker, []).append(c.kind)
    for marker, kinds in sorted(by_marker.items()):
        named = any(_names(notes.get(marker, ""), kind) for kind in kinds)
        if named and shown[marker] and shown[marker] != len(kinds):
            found.append(_finding(
                "count_mismatch",
                f"{len(kinds)} symbol(s) {sorted(set(kinds))} read with *{marker}, the page shows"
                f" *{marker} {shown[marker]} time(s)",
                marker=f"*{marker}", kinds=sorted(set(kinds)), read=len(kinds),
                on_page=shown[marker],
            ))  # fmt: skip
    return found


def check(
    read: ReadTopology, legend: Legend, lines: Sequence[str], footnotes: Sequence[str]
) -> list[dict[str, Any]]:
    """Every finding of `read` against the legend and the page's text (rulings 8 to 10)."""
    return _labels(read, legend) + _wiring(read) + _symbols(read, lines, footnotes)


def result(
    read: ReadTopology,
    findings: list[dict[str, Any]],
    legend: Legend,
    examples: int,
    prompt_version: str = PROMPT_VERSION,
) -> dict[str, Any]:
    """The tool's result: the topology in `MesskonzeptDraft`'s shapes and the findings."""
    valid = not any(f["code"] in STRUCTURAL for f in findings)
    meter_keys = {"label", "purpose", "directions", "upstream"}
    out: dict[str, Any] = {
        "topology": {
            "meters": [m.model_dump(include=meter_keys) for m in read.meters],
            "components": [c.model_dump(include={"kind", "attached_to"}) for c in read.components],
        },
        "findings": findings,
        "valid": valid,
        "counts": dict(Counter(c.kind for c in read.components)),
        "prompt_version": prompt_version,
        "legend_page": legend.page,
        "examples": examples,
    }
    if not valid:
        out["next_step"] = RERENDER
    return out


# --- few-shot examples (ruling 6) -----------------------------------------------------------


def select_examples(
    session: Session, operator_id: str, cap: int = EXAMPLES_CAP
) -> list[dict[str, Any]]:
    """Draft bodies of approved or committed items of the other operators' documents, oldest
    draft first. The operator comes from the document's row, never from the body."""
    own = select(SourceDocument.sha256).where(SourceDocument.operator_id == operator_id)
    other = select(SourceDocument.sha256).where(SourceDocument.operator_id != operator_id)
    rows = session.scalars(
        select(Draft.body)
        .join(Item, Item.id == Draft.item_id)
        .where(
            Item.state.in_(DECIDED),
            Draft.document_hash.in_(other),
            Draft.document_hash.not_in(own),
        )
        .order_by(Draft.id)
        .limit(cap)
    ).all()
    return [dict(body) for body in rows]
