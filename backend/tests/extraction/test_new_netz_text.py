"""MKC-56 (wave 15, lane A2, ruling A2-2): the text fields of a NEW Netz concept page.

Pinned interface (module `mkc.extraction.new_netz`):

    read_new_netz(pdf: bytes, region: ConceptRegion) -> NewNetzText

with `NewNetzText.fields` a `mkc.extraction.text.TextFields` and `NewNetzText.formulas` a
`list[mkc.extraction.draft.Formula]` (the draft schema's place for formulas, decision 56):

- `fields.title`: the line below the heading, as printed, with its VBEW reference
  (`... (in Anlehnung an VBEW MK Z1)`); on MK 8a and 8b the reference is its own smaller line
  at the right and is joined to the title with one space. Not the heading, not `Nur in
  Absprache mit dem Netzbetreiber`, not the right column (on MK 6 it starts beside the title).
- `fields.applications`: on MK 6 to 8b first `Nur in Absprache mit dem Netzbetreiber` (an
  applicability condition, ruling A2-10), then the explanation text in the right column, one
  item per paragraph (a blank line ends a paragraph; wrapped lines joined with one space),
  without the formula block (`Die Energiemengen berechnen sich wie folgt:` and its
  formulas). A paragraph after the formulas that has no `=` (`Hinweis: ...`) is explanation
  again.
- `formulas`: each printed formula in order, `provenance == "printed"`; a formula that wraps
  (after `=`, after a trailing minus, or before its `=`) is one expression; a blank line between
  formulas (MK 7) does not end the block.
- `fields.stated_lbs` is empty: NEW Netz prints no LBS code; every code is inferred later and
  never shown as stated. `fields.footnotes` is empty (none is printed).
- Diagram labels level with a right-column line (`optional`, `Z 1 Z 2`, `Z 2`) and
  the page number are in no field.
"""

from typing import Any

import pytest

from tests.extraction.new_netz_pdf import (
    CONCEPTS,
    FORMULA_HEADER,
    HINTS,
    NOTE,
    new_netz_pdf,
)


def _read_all() -> dict[str, Any]:
    from mkc.extraction.new_netz import read_new_netz, segment_new_netz

    pdf = new_netz_pdf()
    return {r.number_hint: read_new_netz(pdf, r) for r in segment_new_netz(pdf)}


@pytest.fixture(scope="module")
def texts() -> dict[str, Any]:
    return _read_all()


def _formulas(texts: dict[str, Any], hint: str) -> list[str]:
    return [f.expression for f in texts[hint].formulas]


def test_every_concept_has_text_fields_and_printed_formulas(texts: dict[str, Any]) -> None:
    from mkc.extraction.draft import Formula
    from mkc.extraction.text import TextFields

    assert list(texts) == HINTS
    for hint, text in texts.items():
        assert isinstance(text.fields, TextFields), hint
        assert all(isinstance(f, Formula) for f in text.formulas), hint
        assert all(f.provenance == "printed" for f in text.formulas), hint


def test_no_lbs_code_is_stated_and_no_footnote_is_made_up(texts: dict[str, Any]) -> None:
    for hint, text in texts.items():
        assert text.fields.stated_lbs == [], hint
        assert text.fields.footnotes == [], hint


def test_the_title_is_the_printed_line_with_its_vbew_reference(texts: dict[str, Any]) -> None:
    assert texts["0"].fields.title == "Standardfälle ohne EEG / KWKG (in Anlehnung an VBEW MK Z1)"
    assert texts["5"].fields.title == (
        "Kaufmännisch-bilanzielle Weitergabe gemäß § 11 Abs. 2 EEG (in Anlehnung an VBEW MK A3)"
    )
    assert texts["7"].fields.title == (
        "Überschusseinspeisung mehrerer Erzeugungsanlagen (Erweiterungen)"
        " (in Anlehnung an VBEW MK B3)"
    )


def test_mk6_has_no_vbew_reference_and_its_column_beside_the_title_stays_out(
    texts: dict[str, Any],
) -> None:
    # MK 6's explanation starts at 110 pt, 5 pt below the title line and level with nothing
    # of it; the note `Nur in Absprache ...` sits level with the column's second line.
    assert texts["6"].fields.title == "Überschusseinspeisung mehrerer Energiearten"


def test_a_vbew_reference_on_its_own_line_joins_the_title(texts: dict[str, Any]) -> None:
    expected = (
        "Erzeugungsanlage mit Haushalt und steuerbaren Verbrauchseinrichtungen"
        " (in Anlehnung an VBEW MK C3)"
    )
    for hint in ("8a", "8b"):
        assert texts[hint].fields.title == expected, hint
        assert not any("VBEW" in a for a in texts[hint].fields.applications), hint


def test_the_title_holds_neither_heading_nor_note_nor_page_number(texts: dict[str, Any]) -> None:
    for hint, text in texts.items():
        title = text.fields.title
        assert "Messkonzept" not in title and f"(MK {hint})" not in title, hint
        assert NOTE not in title, hint
        assert title == title.strip() and "  " not in title, hint


def test_the_explanation_paragraphs_are_the_applications(texts: dict[str, Any]) -> None:
    assert texts["0"].fields.applications == [
        "Da durch die NEW Netz bei Neuanlagen nur noch moderne Messeinrichtungen (mME)"
        " eingesetzt werden, werden alle Zähler als Zwei-Energierichtungszähler ausgeliefert.",
        "Es erfolgt aber nur die Abrechnung des Bezugslaufwerks.",
    ]
    assert texts["2"].fields.applications == [
        "Messkonzept 2 kann nur angewendet werden, wenn die Mengen nicht benötigt werden."
    ]
    assert texts["8a"].fields.applications == [
        NOTE,
        "Für den Bezug der Ladeeinrichtung über Z1 und des Haushalts über Z2 sind zwei"
        " Verträge nötig.",
    ]


def test_a_paragraph_after_the_formulas_is_explanation_again(texts: dict[str, Any]) -> None:
    assert texts["1"].fields.applications == [
        "Alle Zähler werden als Zwei-Energierichtungszähler ausgeliefert.",
        "Hinweis: Auf Basis der BGH-Entscheidung besteht jederzeit die bilanzielle"
        " Zuordnungspflicht.",
    ]


def test_mk6_explanation_beside_title_and_note_and_after_the_formulas(
    texts: dict[str, Any],
) -> None:
    applications = [
        a for a in texts["6"].fields.applications if not a.startswith("Die abgebildete")
    ]  # the diagram's own note (x = 406 pt) is not pinned either way
    assert applications == [
        NOTE,
        "Bei der NEW Netz werden bei Neuanlagen nur noch moderne Messeinrichtungen (mME)"
        " eingesetzt.",
        "Messkonzept 6 wird angewendet, wenn zwei Erzeugungsanlagen betrieben werden.",
        "Um den Anspruch auf Einspeisevergütung für die Erzeugungsanlage nicht zu verlieren,"
        " sind Energieflussrichtungssensoren (EnFluRi) nötig.",
    ]


def test_the_formula_block_is_not_in_the_applications(texts: dict[str, Any]) -> None:
    for hint, text in texts.items():
        for application in text.fields.applications:
            assert FORMULA_HEADER not in application, hint
            assert "=" not in application, (hint, application)


def test_the_formulas_are_read_as_printed(texts: dict[str, Any]) -> None:
    assert _formulas(texts, "0") == []
    assert _formulas(texts, "2a") == []
    assert _formulas(texts, "2") == ["Bezug = Bezug Z1", "Einspeisung = Einspeisung Z1"]
    assert _formulas(texts, "5") == [
        "Bezug = Bezug Z1 + Erzeugung Z2 - Einspeisung Z1",
        "Einspeisung = Erzeugung Z2",
    ]
    assert _formulas(texts, "8b") == [
        "Entnahme Ladeeinrichtung = Z1 - Z2",
        "Entnahme Wärmepumpe = Z2 - Z3",
        "Entnahme Haushalt = Z3",
        "Überschusseinspeisung Erzeugungsanlage = Z1",
    ]


def test_a_formula_wrapped_after_its_equals_sign_is_one_formula(texts: dict[str, Any]) -> None:
    assert _formulas(texts, "1") == [
        "Bezug der allgemeinen Verbrauchseinrichtungen = Bezug Z1",
        "Einspeisung = Einspeisung Z2",
        "Bezug der Erzeugungsanlage = Bezug Z2",
    ]


def test_a_formula_wrapped_after_a_minus_is_one_formula(texts: dict[str, Any]) -> None:
    assert _formulas(texts, "6") == [
        "Bezug = Bezug Z1",
        "Einspeisung Erzeugungsanlage 2 = Einspeisung Z2",
        "Einspeisung Erzeugungsanlage 1 = Einspeisung Z1 - Einspeisung Z2",
        "Selbstverbrauch = Erzeugung - Einspeisung",
    ]


def test_a_formula_wrapped_before_its_equals_sign_is_one_formula(texts: dict[str, Any]) -> None:
    assert _formulas(texts, "8") == [
        "Entnahme unterbrechbare Verbrauchseinrichtung = Z1 - Z2",
        "Entnahme Haushalt = Z2",
        "Überschusseinspeisung Erzeugungsanlage = Z1",
    ]


def test_blank_lines_between_formulas_do_not_end_the_block(texts: dict[str, Any]) -> None:
    assert _formulas(texts, "7") == [
        "Bezug = Bezug Z1",
        "Einspeisung Erzeugungsanlage 1 = Z1L * Z2 / (Z2 + Z3)",
        "Einspeisung Erzeugungsanlage 2 = Z1L * Z3 / (Z2 + Z3)",
    ]


def test_diagram_labels_and_the_page_number_are_in_no_field(texts: dict[str, Any]) -> None:
    for number, (hint, text) in enumerate(texts.items(), 2):
        values = [
            text.fields.title,
            *text.fields.applications,
            *(f.expression for f in text.formulas),
        ]
        for value in values:
            for label in (
                "optional",
                "Z 1 Z 2",
                "Z 2",
                "Netzanschluss",
                "Eigentumsgrenze",
            ):
                assert label not in value, (hint, label, value)
            assert not value.endswith(f" {number}"), (hint, "the page number", value)
            assert value != str(number), (hint, "the page number")


def test_every_concept_of_the_fixture_is_read(texts: dict[str, Any]) -> None:
    assert [c.number for c in CONCEPTS] == list(texts)


def test_the_note_is_the_first_application_where_it_is_printed(texts: dict[str, Any]) -> None:
    # Ruling A2-10: `Nur in Absprache mit dem Netzbetreiber` is an applicability condition, so
    # it is an application line, first (it is printed under the title, above the column).
    for concept in CONCEPTS:
        applications = texts[concept.number].fields.applications
        if concept.note:
            assert applications[0] == NOTE, concept.number
            assert applications.count(NOTE) == 1, concept.number
        else:
            assert NOTE not in applications, concept.number
    assert [c.number for c in CONCEPTS if c.note] == ["6", "7", "8", "8a", "8b"]
