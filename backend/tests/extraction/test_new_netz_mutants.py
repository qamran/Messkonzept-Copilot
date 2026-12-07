"""MKC-56 (test agent's mutation pass): rules of `segment_new_netz` and `read_new_netz` the
acceptance tests left open. Each test names the mutants it kills (lane file, "Mutation pass
(MKC-56)")."""

from typing import Any

import pytest

from tests.extraction.new_netz_pdf import (
    CONCEPTS,
    FORMULA_HEADER,
    MK2,
    MK6,
    SIZE,
    TITLE_TOP,
    Concept,
    new_netz_pdf,
    page,
)
from tests.extraction.sachsen_pdf import Text, make_landscape_pdf

LOGO_LEFT, LOGO_TOP, LOGO_RIGHT = 689.6, 502.2, 818.9


def _segment(pdf: bytes) -> list[Any]:
    from mkc.extraction.new_netz import segment_new_netz

    return segment_new_netz(pdf)


@pytest.mark.parametrize(
    "heading",
    [
        "Messkonzept 2 (MK 3):",  # seg-1: the two numbers must agree
        "Anhang Messkonzept 2 (MK 2):",  # seg-2: the heading opens the line
        "Messkonzept 2 (MK 2)",  # seg-3: the colon is part of the heading
    ],
)
def test_only_a_whole_consistent_heading_opens_a_concept(heading: str) -> None:
    items = [Text(55.2, 86.4, heading, 15.8), Text(55.2, TITLE_TOP, "Titel", 14.0)]
    assert _segment(make_landscape_pdf([items], SIZE)) == []


def test_the_logo_and_the_page_number_stay_out_of_the_region() -> None:
    # seg-5 (page number kept), seg-7 (no footer limit for graphics), seg-9 (a lower band):
    # without a diagram label in the footer band, the region ends above the logo.
    for concept, region in zip(CONCEPTS, _segment(new_netz_pdf()), strict=True):
        _, _, x1, bottom = region.bbox
        assert x1 < LOGO_RIGHT, (concept.number, "the logo's right edge is left out")
        if concept is not MK6:
            assert bottom < LOGO_TOP, (concept.number, "ends above the logo and page number")


def test_a_diagram_label_in_the_footer_band_stays_in_the_region() -> None:
    # seg-6: only a page number (digits) is dropped from the footer band; MK 6's label
    # `Neue Anlage Bestandsanlage` (top 502.8 pt as given, below the band) is content.
    regions = {r.number_hint: r for r in _segment(new_netz_pdf())}
    assert regions["6"].bbox[3] > 510, "reaches the label's bottom (about 514 pt)"


def test_a_smaller_label_on_the_title_line_is_not_title() -> None:
    # rd-3: the title is the words of the first line in the title's own type size.
    from mkc.extraction.new_netz import read_new_netz, segment_new_netz

    pdf = make_landscape_pdf([[*page(MK2, 1), Text(10.0, TITLE_TOP + 2, "Z 9", 8.8)]], SIZE)
    (region,) = segment_new_netz(pdf)
    title = read_new_netz(pdf, region).fields.title
    assert title == "Überschusseinspeisung gemäß EEG / KWKG (in Anlehnung an VBEW MK A2)"


def test_a_blank_line_after_the_formula_header_keeps_the_block() -> None:
    # rd-8: the header alone in its paragraph still opens the formula block.
    from mkc.extraction.new_netz import read_new_netz, segment_new_netz

    concept = Concept(
        "3",
        "Titel",
        blocks=[["Erklärung in einer Zeile."], [FORMULA_HEADER, None, "Bezug = Bezug Z1"]],
    )
    pdf = make_landscape_pdf([page(concept, 1)], SIZE)
    (region,) = segment_new_netz(pdf)
    text = read_new_netz(pdf, region)
    assert [f.expression for f in text.formulas] == ["Bezug = Bezug Z1"]
    assert text.fields.applications == ["Erklärung in einer Zeile."]
