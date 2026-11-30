"""MKC-28: guards for the fixtures of the red tests (green now, on purpose).

The red tests stop at `validate_draft`'s `not_implemented` today, so none of their fixture
lines run. These guards prove, on the current code, that the synthetic document and the
drafts say what the red tests assume: the printed code is read, the table row is read, the
legend is read, the codes are what they claim, and the baseline draft is a valid draft.
"""

from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.legend import extract_legend
from mkc.extraction.tables import extract_tables
from mkc.extraction.text import page_lines, read_page
from mkc.reference.lbs import is_valid_code
from tests.extraction.diagrams import BBOX, PLAIN_PAGE, PV_PAGE
from tests.extraction.validation import (
    BAD_DIGIT_PRINTED,
    CODE,
    CONDITION,
    CONSUMPTION,
    FLAT_RATE,
    INVENTED,
    NOT_IN_CODELISTE,
    OTHER_VALID,
    SHIFTED,
    TABLE_ROW,
    all_codes,
    document,
    draft,
    lbs_bullet,
)


def test_the_codes_are_what_the_tests_say() -> None:
    codes = all_codes()
    assert len(codes) == 15
    assert {CODE, OTHER_VALID, CONSUMPTION, FLAT_RATE} <= set(codes)
    assert is_valid_code(CODE) and is_valid_code(OTHER_VALID)
    assert not is_valid_code(SHIFTED), "the wave 4 shift fails the check digit"
    assert not is_valid_code(BAD_DIGIT_PRINTED.replace(" ", ""))
    assert is_valid_code(NOT_IN_CODELISTE) and NOT_IN_CODELISTE not in codes
    assert is_valid_code(INVENTED) and INVENTED not in codes


def test_the_printed_bullet_is_read_as_a_stated_code() -> None:
    fields = read_page(document(pv_extra=[lbs_bullet()]), PV_PAGE, BBOX)
    assert [(s.code, s.condition) for s in fields.stated_lbs] == [(CODE, CONDITION)]


def test_a_misprinted_check_digit_is_read_as_printed() -> None:
    fields = read_page(document(pv_extra=[lbs_bullet(BAD_DIGIT_PRINTED)]), PV_PAGE, BBOX)
    assert [s.code for s in fields.stated_lbs] == [BAD_DIGIT_PRINTED.replace(" ", "")]


def test_without_a_bullet_the_page_states_no_code() -> None:
    assert read_page(document(), PV_PAGE, BBOX).stated_lbs == []
    assert extract_tables(document(), "lbs") == []


def test_the_table_row_is_read() -> None:
    (row,) = extract_tables(document(table=[TABLE_ROW]), "lbs")
    assert (row.code, row.concepts) == (CODE, ["3", "3.2"])


def test_the_region_text_holds_the_diagram_labels_spaced() -> None:
    text = [ln.text for ln in page_lines(document(), PV_PAGE, BBOX)]
    assert {"Z 1", "Z 2", "G", "*2"} <= set(text)
    assert "Z 2" not in [ln.text for ln in page_lines(document(), PLAIN_PAGE, BBOX)]
    joined = " ".join(text)
    for absent in ("Y4", "SE", "Steuereinheit", "Summenz"):
        assert absent not in joined, absent


def test_the_umlaut_of_summenzaehler_survives_the_pdf() -> None:
    text = [ln.text for ln in page_lines(document(pv_extra=["Z1 als Summenzähler"]), PV_PAGE, BBOX)]
    assert "Z1 als Summenzähler" in text


def test_the_legend_is_read() -> None:
    legend = extract_legend(document())
    assert {"Z1", "Z2", "Z3", "Z", "G", "B", "SE"} <= set(legend.entries)
    assert "Y4" not in legend.entries and "Y" not in legend.entries


def test_the_baseline_draft_is_a_valid_draft() -> None:
    body = draft("0" * 64)
    MesskonzeptDraft.model_validate(body)
    assert body["number"] == "3" and body["source"]["page"] == PV_PAGE
