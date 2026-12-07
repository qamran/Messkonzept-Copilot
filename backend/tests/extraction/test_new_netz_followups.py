"""MKC-535 (wave 16, lane A2): NEW Netz follow-ups from PR #534 (rulings A2-12, A2-16-1/2).

Red tests, items 1 to 4 of the issue:

1. `validate.read_region` and `operations._page_text` read a `new-netz` page with the
   operator's own reader, as `extract_text` does. Only two things there come from Berlin's
   `fields_of`: the region's stated LBS codes (`read_region`, behind `validate_draft` and
   `check_draft`) and the page's footnotes (`_page_text`, behind `read_diagram`). The NEW Netz
   reader prints neither (decision 232), so for a `new-netz` document `printed_lbs` is empty,
   a `stated` code is `lbs_not_printed`, and a footnote marker the model reads finds no
   footnote. The synthetic page below carries a Berlin-style `LBS` bullet and a `*2)` line in
   its right column, where the two readers disagree. The tests enter through `DocumentOps`
   (`check_draft` with and without `task`, `read_diagram`), not through `read_region` or
   `_page_text`, whose signatures may change. Guards (green now, they must stay green): the
   same page as a Berlin document keeps Berlin's reading, and a meter label printed only in a
   NEW Netz diagram still backs the label rule (the NEW Netz fields hold no diagram label, so
   a switch to the fields alone would break it).
2. The `extract_text` tool description names the printed `formulas`.
3. `mkc.eval.e3_sets.OPERATORS` covers every operator of `operators.yaml`.
4. `extract_text` looks a document's operator up once, not on every uncached call (the
   outcome only: a memo per document hash or the operator id on `ToolEnv` both pass, as long
   as repeated direct calls on one document hit the database at most once).

Not pinned: how the "one lookup" of ruling A2-16-2 is built (left to the review and the
mutation pass). Item 5 (the fixture's explanation lines) has no test: a check would need the
printed catalogue's text in the repo, which the data rules forbid.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item
from mkc.harness.tools import ToolEnv
from tests.extraction.diagrams import (
    DPI,
    Bench,
    bench,
    clean,
    device,
    meter,
    reading,
    vision_model,
)
from tests.extraction.new_netz_pdf import FORMULA_HEADER, SIZE, Concept, page
from tests.extraction.sachsen_pdf import Text, make_landscape_pdf
from tests.extraction.validation import CODE, LBS_NOT_PRINTED, draft, lbs

NEW_NETZ = "new-netz"
BERLIN = "stromnetz-berlin"
LABEL_MISSING = "label_not_in_text"
SYMBOL_UNMATCHED = "symbol_unmatched"

# A Berlin-style `LBS` bullet (the middle dot is one of Berlin's bullet signs and is Latin-1)
# and a footnote-like line in NEW Netz's right column. NEW Netz prints neither; its reader
# keeps both as explanation, Berlin's reads a stated code and a footnote.
BULLET = "· LBS 9992 00000 013 3 (mit gemessener Erzeugung)"
STAR_LINE = "*2) Bei KWK-Anlagen entfällt der Wechselrichter."
CONCEPT = Concept(
    "2a",
    "Überschusseinspeisung mit Erzeugungsmessung",
    vbew="MK A3",
    top=235.0,  # the column's lines sit where no diagram text shares their line
    blocks=[[BULLET], [STAR_LINE], [FORMULA_HEADER, "Bezug = Bezug Z1"]],
    # A meter label printed only in the diagram, on a line no other text shares: no NEW Netz
    # text field holds it (`Z1` is also in the column's formula, so it would not tell).
    labels=[Text(103.4, 400.0, "Z 5", 15.8)],
)
Z1 = meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"], None)
Z5 = meter("Z5", "Zweirichtung", ["Bezug", "Einspeisung"], None)
WR_STAR = device("WR", "Z1", marker="*2")
WR_PLAIN = device("WR", "Z1")


def _pdf() -> bytes:
    return make_landscape_pdf([page(CONCEPT, 1)], SIZE)


def _region(pdf: bytes) -> Any:
    from mkc.extraction.new_netz import segment_new_netz

    regions = segment_new_netz(pdf)
    assert [r.number_hint for r in regions] == ["2a"]
    return regions[0]


def _task(operator_id: str, region: Any) -> dict[str, Any]:
    return {
        "operator_id": operator_id,
        "edition": 1,
        "page": region.page,
        "bbox": list(region.bbox),
        "number_hint": region.number_hint,
    }


def _item_env(b: Bench, operator_id: str, region: Any) -> ToolEnv:
    """An item of the region (its task names the NEW Netz region's page and bbox)."""
    with b.sessions.begin() as session:
        item = Item(
            run_id=b.run_id,
            concept_key=region.number_hint,
            document_hash=b.digest,
            task=_task(operator_id, region),
            state="running",
        )
        session.add(item)
        session.flush()
        return ToolEnv(b.run_id, item.id, b.digest, region.number_hint, step=1)


def _documents(b: Bench) -> Any:
    from mkc.extraction.operations import DocumentOps

    return DocumentOps(b.sessions, b.store)


def _body(
    b: Bench,
    operator_id: str,
    *,
    codes: list[dict[str, Any]],
    meters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    body = draft(b.digest, meters=meters or [Z1], components=[], codes=codes)
    body.update(operator=operator_id, number="2a", title=CONCEPT.title, footnotes=[])
    body["source"] = {"document": b.digest, "page": 1}
    return body


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def _extract_text(b: Bench, env: ToolEnv, region: Any) -> dict[str, Any]:
    result = b.call(env, "extract_text", page=region.page, bbox=list(region.bbox))
    assert result.ok, result.error
    return dict(result.data)


# --- item 1: `read_region` (validate_draft, check_draft) --------------------------------------


def test_the_two_readers_disagree_on_the_synthetic_page() -> None:
    """Guard (green): the page tells the readers apart, so the tests below can fail."""
    from mkc.extraction.new_netz import read_new_netz_page
    from mkc.extraction.text import read_page

    pdf = _pdf()
    region = _region(pdf)
    berlin = read_page(pdf, region.page, region.bbox)
    ours = read_new_netz_page(pdf, region.page, region.bbox)
    assert [s.code for s in berlin.stated_lbs] == [CODE] and berlin.footnotes == [STAR_LINE]
    assert ours.stated_lbs == [] and ours.footnotes == []


def test_check_draft_takes_a_new_netz_regions_codes_from_its_reader(
    db: sessionmaker[Session],
) -> None:
    """The `task=` path (an imported record, no item): `printed_lbs` is what `extract_text`
    states for the region, none for NEW Netz."""
    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    env = _item_env(b, NEW_NETZ, region)
    assert _extract_text(b, env, region)["stated_lbs"] == []

    task_env = ToolEnv(b.run_id, None, b.digest, region.number_hint)
    report = _documents(b).check_draft(
        _body(b, NEW_NETZ, codes=[lbs(provenance="inferred")]),
        task_env,
        task=_task(NEW_NETZ, region),
    )
    assert report["printed_lbs"] == [], report


def test_a_code_stated_on_a_new_netz_page_is_not_printed(db: sessionmaker[Session]) -> None:
    """The item path: NEW Netz prints no LBS code, so a `stated` code is `lbs_not_printed`
    (never shown as stated by the operator), even where a column line looks like a bullet."""
    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    env = _item_env(b, NEW_NETZ, region)

    report = _documents(b).check_draft(_body(b, NEW_NETZ, codes=[lbs()]), env)
    assert report["printed_lbs"] == [], report
    assert LBS_NOT_PRINTED in [e["code"] for e in report["errors"]], report


def test_a_berlin_document_keeps_berlins_reading_of_the_same_page(
    db: sessionmaker[Session],
) -> None:
    """Guard (green): only `new-netz` switches readers."""
    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, BERLIN, with_vision=False)
    env = _item_env(b, BERLIN, region)

    report = _documents(b).check_draft(_body(b, BERLIN, codes=[lbs()]), env)
    assert report["printed_lbs"] == [CODE], report
    assert LBS_NOT_PRINTED not in [e["code"] for e in report["errors"]], report


def test_a_label_printed_in_a_new_netz_diagram_still_backs_the_draft(
    db: sessionmaker[Session],
) -> None:
    """Guard (green): the region text keeps the diagram's labels (`Z 5`, printed only in the
    diagram), which no NEW Netz text field holds."""
    from mkc.extraction.new_netz import read_new_netz_page

    pdf = _pdf()
    region = _region(pdf)
    fields = read_new_netz_page(pdf, region.page, region.bbox).model_dump_json()
    assert "Z 5" not in fields and "Z5" not in fields, "the label must be in no text field"
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    env = _item_env(b, NEW_NETZ, region)

    report = _documents(b).check_draft(_body(b, NEW_NETZ, codes=[], meters=[Z5]), env)
    assert LABEL_MISSING not in [e["code"] for e in report["errors"]], report
    missing = _body(b, NEW_NETZ, codes=[], meters=[meter("Z7", "Zweirichtung", ["Bezug"], None)])
    report = _documents(b).check_draft(missing, env)
    assert LABEL_MISSING in [e["code"] for e in report["errors"]], report


# --- item 1: `_page_text` (read_diagram) -----------------------------------------------------


def _read(
    db: sessionmaker[Session], operator_id: str, inverter: dict[str, Any] = WR_STAR
) -> list[str]:
    """`read_diagram` on the region of the synthetic page in a document of `operator_id`; the
    model reads Z1 and an unlabelled inverter (by default with the marker `*2`). Returns the
    finding codes."""
    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(reading(meters=[Z1], components=[inverter])), pdf, operator_id)
    env = _item_env(b, operator_id, region)
    rendered = b.call(env, "render_region", page=region.page, bbox=list(region.bbox), dpi=DPI)
    assert rendered.ok, rendered.error
    result = b.call(env, "read_diagram", image_ref=rendered.data["image_ref"])
    assert result.ok, result.error
    return [f["code"] for f in result.data["findings"]]


def test_read_diagram_finds_no_footnote_on_a_new_netz_page(db: sessionmaker[Session]) -> None:
    """NEW Netz prints no footnote (`extract_text` gives none), so the `*2)` line of its
    column backs no marker the model reads: the inverter is `symbol_unmatched`."""
    assert SYMBOL_UNMATCHED in _read(db, NEW_NETZ)


def test_read_diagram_keeps_berlins_footnotes(db: sessionmaker[Session]) -> None:
    """Guard (green): on a Berlin document the `*2)` footnote names the inverter."""
    assert SYMBOL_UNMATCHED not in _read(db, BERLIN)


def test_read_diagram_still_gets_a_new_netz_pages_text(db: sessionmaker[Session]) -> None:
    """Guard (green): an unlabelled inverter without a marker is backed by the page text (the
    column names the Wechselrichter), so `_page_text` must keep the page's lines."""
    assert SYMBOL_UNMATCHED not in _read(db, NEW_NETZ, WR_PLAIN)


# --- item 2: the `extract_text` description ----------------------------------------------------


def test_the_extract_text_description_names_the_printed_formulas() -> None:
    from mkc.harness.registry import default_registry

    tool = {t.name: t for t in default_registry().for_context("item")}["extract_text"]
    assert "formulas" in tool.description, tool.description
    # Guard (green): only the description changes.
    assert set(tool.args_model.model_fields) == {"page", "bbox"}
    assert (tool.side_effect, tool.deterministic, tool.cacheable) == (False, True, True)


# --- item 3: the E3 operators ------------------------------------------------------------------


def test_the_e3_operators_cover_every_configured_operator() -> None:
    from mkc.eval.e3_sets import OPERATORS
    from mkc.extraction.operators import load_operators

    assert set(OPERATORS) == set(load_operators()), OPERATORS
    assert NEW_NETZ in OPERATORS


# --- item 4: one operator lookup per document --------------------------------------------------


class CountingSessions:
    """A `sessionmaker` that counts the sessions it opens."""

    def __init__(self, inner: sessionmaker[Session]) -> None:
        self.inner = inner
        self.opened = 0

    def __call__(self, *args: Any, **kwargs: Any) -> Session:
        self.opened += 1
        return self.inner(*args, **kwargs)

    def begin(self, *args: Any, **kwargs: Any) -> Any:
        self.opened += 1
        return self.inner.begin(*args, **kwargs)


def test_extract_text_looks_a_documents_operator_up_once(db: sessionmaker[Session]) -> None:
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import TextArgs

    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    counting = CountingSessions(db)
    ops = DocumentOps(counting, b.store)  # type: ignore[arg-type]
    env = ToolEnv(b.run_id, 1, b.digest, region.number_hint)
    args = TextArgs(page=region.page, bbox=list(region.bbox))

    results = [ops.extract_text(args, env) for _ in range(3)]
    assert all(r["formulas"] == [{"expression": "Bezug = Bezug Z1", "provenance": "printed"}]
               for r in results), results  # fmt: skip
    assert counting.opened <= 1, f"{counting.opened} database sessions for 3 calls on one document"
