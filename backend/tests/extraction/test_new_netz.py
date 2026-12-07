"""MKC-56 (wave 15, lane A2, ruling A2-2): NEW Netz segmentation (feature 78).

Pinned interface (module `mkc.extraction.new_netz`, named like `mkc.extraction.sachsen`):

    segment_new_netz(pdf: bytes) -> list[ConceptRegion]

registered in `SEGMENTERS["new-netz"]` (`mkc.extraction.segment`), so
`segment_document(doc, store=...)` dispatches `operator_id == "new-netz"` to it.

Layout (the real catalogue, Stand 10.09.2025, see `new_netz_pdf.py`): page 1 is a cover;
pages 2 to 11 hold one concept each, opening with `Messkonzept <n> (MK <n>):`. The
`number_hint` is <n> as printed: `0`, `1`, `2`, `2a`, `5`, `6`, `7`, `8`, `8a`, `8b`. A body
line that cites a concept (`Messkonzept 2 kann nur ...`) is not a heading. The region is the
whole concept (heading, title, diagram and the right column), not the page background.
"""

import io
from datetime import UTC, datetime
from typing import Any

import pytest

from mkc.harness.blobs import PREFIX
from tests.extraction.conftest import MemoryStore
from tests.extraction.new_netz_pdf import (
    CONCEPTS,
    COVER,
    HINTS,
    MK2,
    MK6,
    SIZE,
    WIDTH,
    Concept,
    new_netz_pdf,
    page,
    single_page_pdf,
)
from tests.extraction.sachsen_pdf import Text, make_landscape_pdf

HEIGHT = SIZE[1]


def _segment(pdf: bytes) -> list[Any]:
    from mkc.extraction.new_netz import segment_new_netz

    return segment_new_netz(pdf)


def test_the_cover_is_skipped_and_each_concept_page_gives_one_region() -> None:
    from mkc.extraction.segment import ConceptRegion

    regions = _segment(new_netz_pdf())
    assert all(isinstance(r, ConceptRegion) for r in regions)
    assert [r.page for r in regions] == list(range(2, 12))
    assert [r.number_hint for r in regions] == HINTS


def test_the_keys_are_the_mk_numbers_as_printed() -> None:
    hints = [r.number_hint for r in _segment(new_netz_pdf())]
    assert hints == ["0", "1", "2", "2a", "5", "6", "7", "8", "8a", "8b"]
    assert "0" in hints, "MK 0 is a concept; its key `0` is not dropped as falsy"
    assert all(h and " " not in h and "MK" not in h and ":" not in h for h in hints)


def test_the_cover_alone_gives_no_region() -> None:
    assert _segment(make_landscape_pdf([COVER], SIZE)) == []


def test_a_page_without_a_heading_gives_no_region() -> None:
    legend = [
        Text(55.2, 86.4, "Legende", 15.8),
        Text(555.4, 160.1, "Messkonzept 2 (MK 2): siehe Seite 4", 10.6),
        Text(33.5, 512.7, "12", 7.9),
    ]
    assert _segment(make_landscape_pdf([legend], SIZE)) == []


def test_a_body_line_that_cites_a_concept_is_not_a_heading() -> None:
    # MK 2's right column opens with `Messkonzept 2 kann nur angewendet werden, wenn`, MK 5's
    # with `Messkonzept 5 wird nur ...` and cites `Messkonzept 1`: still one region per page.
    regions = _segment(new_netz_pdf())
    assert [r.number_hint for r in regions].count("2") == 1
    assert [r.number_hint for r in regions].count("1") == 1
    cited = Concept("4", "Titel", blocks=[["Messkonzept 9 (MK 9): wie oben"]])
    (region,) = _segment(single_page_pdf(cited))
    assert region.number_hint == "4"


@pytest.mark.parametrize("concept", CONCEPTS, ids=HINTS)
def test_a_single_concept_page_gives_its_own_key(concept: Concept) -> None:
    (region,) = _segment(single_page_pdf(concept))
    assert region.page == 1
    assert region.number_hint == concept.number


@pytest.mark.parametrize(
    "heading", ["Messkonzept 3", "Messkonzept (MK 3):", "MK 3:", "Konzept 3 (MK 3):"]
)
def test_only_the_printed_heading_shape_opens_a_concept(heading: str) -> None:
    items = [Text(55.2, 86.4, heading, 15.8), Text(55.2, 105.0, "Titel", 14.0)]
    assert _segment(make_landscape_pdf([items], SIZE)) == []


def _column_right_edges(pdf: bytes) -> list[float]:
    """Per concept page, the right edge of its widest right-column word (x0 >= 550 pt, above
    the logo band), measured, not assumed: the logo (to x = 818.9) is wider still."""
    import pdfplumber

    with pdfplumber.open(io.BytesIO(pdf)) as document:
        return [
            max(float(w["x1"]) for w in p.extract_words() if w["x0"] >= 550 and w["top"] < 495)
            for p in document.pages[1:]
        ]


def test_a_region_covers_the_whole_concept_but_not_the_page_background() -> None:
    pdf = new_netz_pdf()
    edges = _column_right_edges(pdf)
    for concept, region, edge in zip(CONCEPTS, _segment(pdf), edges, strict=True):
        x0, top, x1, bottom = region.bbox
        assert 80 <= top <= 92, (concept.number, "starts at the heading (glyph top about 90 pt)")
        assert x0 <= concept.x + 0.5, (concept.number, "reaches left to the heading")
        assert x0 > 0.1, (concept.number, "the page background (from x = 0.1) is left out")
        assert x1 >= edge - 0.5, (concept.number, "takes in the right column", edge)
        assert x1 < WIDTH - 0.5, (concept.number, "the page background (to x = 842) is left out")
        assert bottom >= 485, (concept.number, "reaches the consumer labels (y = 479.7 pt)")
        assert bottom < 534.4, (concept.number, "ends above the background's bottom edge")
        assert bottom <= HEIGHT


def test_a_second_concept_shape_on_one_page_still_gives_one_region() -> None:
    # One concept per page: a heading-like line further down (a citation in the diagram) is not
    # a second region.
    items = [*page(MK2, 1), Text(55.2, 300.0, "Messkonzept 7 (MK 7):", 15.8)]
    regions = _segment(make_landscape_pdf([items], SIZE))
    assert [r.number_hint for r in regions] == ["2"]


def test_mk6_without_a_vbew_reference_is_still_a_concept() -> None:
    assert MK6.vbew is None
    (region,) = _segment(single_page_pdf(MK6))
    assert region.number_hint == "6"


def test_segment_document_dispatches_new_netz_to_the_new_segmenter() -> None:
    from mkc.extraction.fetch import SourceDocument
    from mkc.extraction.new_netz import segment_new_netz
    from mkc.extraction.segment import SEGMENTERS, segment_document

    assert SEGMENTERS["new-netz"] is segment_new_netz
    store = MemoryStore()
    pdf = new_netz_pdf()
    ref = store.put(pdf)
    doc = SourceDocument(
        operator_id="new-netz", url="https://x.example/a.pdf",
        sha256=ref.removeprefix(PREFIX), fetched_at=datetime.now(UTC), page_count=11,
        edition=1, new_edition=False,
    )  # fmt: skip
    assert segment_document(doc, store=store) == segment_new_netz(pdf)
    assert len(segment_document(doc, store=store)) == 10


def test_berlin_and_sachsennetze_keep_their_segmenters() -> None:
    from mkc.extraction.sachsen import segment_sachsen
    from mkc.extraction.segment import SEGMENTERS, segment_berlin

    assert SEGMENTERS["stromnetz-berlin"] is segment_berlin
    assert SEGMENTERS["sachsennetze"] is segment_sachsen
    assert set(SEGMENTERS) == {"stromnetz-berlin", "sachsennetze", "new-netz"}
