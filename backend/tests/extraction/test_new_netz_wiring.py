"""MKC-56 (wave 15, lane A2, ruling A2-8): NEW Netz's text reader behind the `extract_text`
item tool.

- `TextFields` has an optional `formulas: list[Formula]`, empty by default, so the Berlin and
  SachsenNetze readers are unchanged.
- `DocumentOps.extract_text` reads a page of a `new-netz` document with `read_new_netz` (one
  dispatch per operator, as `SEGMENTERS` does for `segment_document`) and returns its
  printed formulas; any other document gives exactly the four keys it gave before (an empty
  `formulas` is left out of the JSON, so tool results and the tool cache stay as they were).
- Without a bbox the NEW Netz reader reads the whole page.
"""

from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.tools import ToolEnv
from mkc.models.types import ToolCall
from tests.extraction.conftest import FakeGet, MemoryStore
from tests.extraction.new_netz_pdf import NOTE, new_netz_pdf
from tests.extraction.synthetic import CONCEPT_BBOX, concept_page_pdf

FOUR_KEYS = {"title", "applications", "footnotes", "stated_lbs"}


def _registry(
    sessions: sessionmaker[Session], store: MemoryStore, operator_id: str, pdf: bytes
) -> tuple[Any, ToolEnv]:
    from mkc.extraction.fetch import fetch_document
    from mkc.extraction.operations import DocumentOps
    from mkc.extraction.operators import load_operators
    from mkc.harness.registry import default_registry

    url = load_operators()[operator_id].url
    doc = fetch_document(operator_id, sessions=sessions, store=store, get=FakeGet([(url, pdf)]))
    registry = default_registry((), documents=DocumentOps(sessions, store))
    env = ToolEnv(run_id=1, item_id=2, document_hash=doc.sha256, concept_key="x")
    return registry, env


def test_text_fields_have_no_formulas_by_default() -> None:
    from mkc.extraction.text import TextFields, extract_text
    from tests.extraction.test_text import _region

    fields = TextFields(title="t", applications=[], footnotes=[], stated_lbs=[])
    assert fields.formulas == []
    assert extract_text(concept_page_pdf(), _region(1, "4.4")).formulas == []


def test_extract_text_reads_a_new_netz_page_with_its_formulas(
    sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    from mkc.extraction.new_netz import read_new_netz, segment_new_netz

    pdf = new_netz_pdf()
    mk6 = next(r for r in segment_new_netz(pdf) if r.number_hint == "6")
    registry, env = _registry(sessions, store, "new-netz", pdf)
    call = ToolCall(id="c", name="extract_text", args={"page": mk6.page, "bbox": list(mk6.bbox)})
    result = registry.execute(call, "item", env)
    assert result.ok, result.error
    assert result.data == read_new_netz(pdf, mk6).fields.model_dump(mode="json")
    assert result.data["title"] == "Überschusseinspeisung mehrerer Energiearten"
    assert result.data["applications"][0] == NOTE
    assert result.data["stated_lbs"] == []
    assert result.data["formulas"][0] == {"expression": "Bezug = Bezug Z1", "provenance": "printed"}
    assert len(result.data["formulas"]) == 4


def test_extract_text_without_a_bbox_reads_the_whole_new_netz_page(
    sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    from mkc.extraction.new_netz import read_new_netz, segment_new_netz

    pdf = new_netz_pdf()
    mk1 = next(r for r in segment_new_netz(pdf) if r.number_hint == "1")
    registry, env = _registry(sessions, store, "new-netz", pdf)
    result = registry.execute(
        ToolCall(id="c", name="extract_text", args={"page": mk1.page}), "item", env
    )
    assert result.ok, result.error
    expected = read_new_netz(pdf, mk1)
    assert result.data["title"] == expected.fields.title
    assert [f["expression"] for f in result.data["formulas"]] == [
        f.expression for f in expected.formulas
    ]


def test_a_berlin_document_keeps_its_reader_and_its_four_keys(
    sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    from mkc.extraction.text import read_page

    pdf = concept_page_pdf()
    registry, env = _registry(sessions, store, "stromnetz-berlin", pdf)
    call = ToolCall(id="c", name="extract_text", args={"page": 1, "bbox": list(CONCEPT_BBOX)})
    result = registry.execute(call, "item", env)
    assert result.ok, result.error
    assert set(result.data) == FOUR_KEYS
    expected = read_page(pdf, 1, CONCEPT_BBOX).model_dump(mode="json")
    assert result.data == {k: v for k, v in expected.items() if k in FOUR_KEYS}


def test_a_sachsennetze_document_keeps_the_default_reader(
    sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    from mkc.extraction.text import read_page

    pdf = concept_page_pdf()
    registry, env = _registry(sessions, store, "sachsennetze", pdf)
    result = registry.execute(ToolCall(id="c", name="extract_text", args={"page": 1}), "item", env)
    assert result.ok, result.error
    assert set(result.data) == FOUR_KEYS
    assert result.data["title"] == read_page(pdf, 1).title


def test_a_formula_wrapped_after_a_printed_minus_sign_is_one_formula() -> None:
    # The synthetic catalogue writes `-` (Latin-1); the real PDF may print an en dash or the
    # minus sign U+2212 at a line's end. Either keeps the formula open.
    from mkc.extraction.new_netz import _formulas

    for minus in ("-", "\u2013", "\u2212"):
        lines = [f"Einspeisung 1 = Einspeisung Z1 {minus}", "Einspeisung Z2", "Bezug = Z1"]
        assert _formulas(lines) == [f"Einspeisung 1 = Einspeisung Z1 {minus} Einspeisung Z2",
                                    "Bezug = Z1"]  # fmt: skip
