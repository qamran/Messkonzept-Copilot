"""MKC-28 mutation pass (test agent): tests that kill the real gaps among the survivors in the
code-only parts of `validate_draft` (no database, no model). Each test names its mutant(s);
all pass on the code as built (head `b33c081`).

- `join_words` (V1, V2, V3, V6, V9): a subscript is smaller, close to the right and lower;
  only short words of one size join.
- the label pattern (V11 to V15): spaces between a label's characters, not inside another
  word or number, case-insensitive, a number after it only for a component.
- components (V16, V17): only a legend *device* label backs a kind; the kind printed itself
  backs it.
- directions and the matcher (V31, V34, V35, V44, V45, B1): purpose first, else both
  directions; a generator or a battery needs an object for it; a MeLo at Ebene 3 counts as
  behind the grid connection.
- bundles (V39): every bundle must fit, not one.
- the legend suffix (D4): a number of two digits (`G12`) counts as the legend's `G`.
"""

from typing import Any

from mkc.extraction.diagram import ReadTopology, check
from mkc.extraction.draft import MesskonzeptDraft, Meter
from mkc.extraction.legend import extract_legend
from mkc.extraction.validate import (
    Region,
    direction,
    fitting,
    join_words,
    label_findings,
    topology_warnings,
)
from mkc.reference.lbs import fits, load_lbs
from tests.extraction.validation import document, draft, meter

STRUCTURES = {s.code: s for s in load_lbs()}
LEGEND = extract_legend(document())
BOTH = "Verbrauch & Erzeugung"


def word(text: str, x0: float, x1: float, top: float, size: float) -> dict[str, Any]:
    return {"text": text, "x0": x0, "x1": x1, "top": top, "size": size}


# --- join_words ------------------------------------------------------------------------------


def test_a_word_as_large_as_its_neighbour_is_no_subscript() -> None:
    """V1: same size, right after it and 5 pt lower: two lines, no label."""
    assert (
        join_words([word("Z", 10.0, 18.0, 100.0, 12.0), word("1", 18.5, 25.0, 105.0, 12.0)]) == []
    )


def test_a_small_word_far_to_the_right_is_no_subscript() -> None:
    """V2: 20 pt away is no subscript."""
    assert join_words([word("Z", 10.0, 18.0, 100.0, 12.0), word("1", 38.0, 42.0, 105.0, 8.0)]) == []


def test_a_small_word_above_is_no_subscript() -> None:
    """V3: a superscript (higher, not lower) is no subscript."""
    assert join_words([word("Z", 10.0, 18.0, 100.0, 12.0), word("1", 18.5, 22.0, 96.0, 8.0)]) == []


def test_a_long_word_starts_no_label() -> None:
    """V6: a long word followed by a short one on its baseline stays apart."""
    words = [word("Verbrauch", 10.0, 70.0, 100.0, 12.0), word("Z", 72.0, 80.0, 100.0, 12.0)]
    assert join_words(words) == []


def test_short_words_of_different_sizes_stay_apart() -> None:
    """V9: one baseline, adjacent, but 12 pt and 8 pt."""
    assert join_words([word("Z", 10.0, 18.0, 100.0, 12.0), word("1", 19.0, 23.0, 100.0, 8.0)]) == []


# --- the label pattern -------------------------------------------------------------------------


def labels_flagged(meters: list[dict[str, Any]], lines: tuple[str, ...]) -> list[str]:
    body = draft("0" * 64, meters=meters, components=[], codes=[])
    errors, _ = label_findings(MesskonzeptDraft.model_validate(body), Region(lines, ()), LEGEND)
    return [str(e.get("label")) for e in errors if e["code"] == "label_not_in_text"]


Z1 = meter("Z1", "Bezug", ["Bezug"], None)


def test_a_label_printed_with_a_wide_space_is_backed() -> None:
    """V11: `Z   1` in a line (too far apart for `join_words`) still backs `Z1`."""
    assert labels_flagged([Z1], ("Z   1",)) == []


def test_a_meter_label_with_a_number_after_it_is_not_backed() -> None:
    """V12: the region prints only `Z1`; a meter `Z` is not backed (numbers only for devices)."""
    assert labels_flagged([meter("Z", "Bezug", ["Bezug"], None)], ("Z1",)) == ["Z"]


def test_a_label_inside_another_word_is_not_backed() -> None:
    """V13: `AZ1` does not print `Z1`."""
    assert labels_flagged([Z1], ("AZ1",)) == ["Z1"]


def test_a_label_followed_by_more_digits_is_not_backed() -> None:
    """V14: `Z12` does not print `Z1`."""
    assert labels_flagged([Z1], ("Z12",)) == ["Z1"]


def test_a_label_in_other_case_is_backed() -> None:
    """V15: the match ignores case (`z1` backs `Z1`)."""
    assert labels_flagged([Z1], ("z1",)) == []


# --- components ------------------------------------------------------------------------------


def component_findings(kind: str, lines: tuple[str, ...]) -> tuple[list[str], list[str]]:
    body = draft("0" * 64, meters=[Z1], components=[{"kind": kind, "attached_to": "Z1"}],
                 codes=[])  # fmt: skip
    errors, warnings = label_findings(
        MesskonzeptDraft.model_validate(body), Region(lines, ()), LEGEND
    )
    return [e["code"] for e in errors], [w["code"] for w in warnings]


def test_a_meter_label_of_the_legend_does_not_back_a_component() -> None:
    """V16: the legend's meter `Zsv` has our code `sVE`; printed, it is no `sVE` device."""
    assert component_findings("sVE", ("Z1", "Zsv")) == ([], ["component_unnamed"])


def test_the_kind_printed_itself_backs_the_component() -> None:
    """V17: `WR` has no legend label; the region printing `WR` backs it."""
    assert component_findings("WR", ("Z1", "WR")) == ([], [])


# --- directions and the matcher --------------------------------------------------------------


def m(purpose: str, directions: list[str]) -> Meter:
    return Meter.model_validate(
        {"label": "Z1", "purpose": purpose, "directions": directions, "upstream": None}
    )


def test_a_purpose_outside_the_table_takes_both_directions() -> None:
    """V31: a Summenzähler for Bezug and Einspeisung is `Verbrauch & Erzeugung`."""
    assert direction(m("Summenzähler", ["Bezug", "Einspeisung"])) == BOTH
    assert direction(m("Summenzähler", ["Bezug"])) == "Verbrauch"


def test_the_purpose_goes_before_the_directions() -> None:
    """V44: a Zweirichtung meter read with one direction is still both."""
    assert direction(m("Zweirichtung", ["Bezug"])) == BOTH


def test_an_einspeisung_meter_is_generation() -> None:
    """V45."""
    assert direction(m("Einspeisung", ["Einspeisung"])) == "Erzeugung"


def as_draft(components: list[dict[str, Any]]) -> MesskonzeptDraft:
    return MesskonzeptDraft.model_validate(draft("0" * 64, meters=[Z1], components=components))


def test_a_generator_on_a_consumption_meter_fits_no_consumption_structure() -> None:
    """V34: `...026` has no object for generation."""
    assert not fitting(as_draft([{"kind": "G", "attached_to": "Z1"}]), STRUCTURES["9992000000026"])
    assert fitting(as_draft([]), STRUCTURES["9992000000026"])


def test_a_battery_on_a_consumption_meter_fits_no_consumption_structure() -> None:
    """V35: `...026` has no object for storage."""
    assert not fitting(as_draft([{"kind": "B", "attached_to": "Z1"}]), STRUCTURES["9992000000026"])


def test_a_melo_at_ebene_3_counts_as_behind_the_grid_connection() -> None:
    """B1: `...183` puts its generation MeLo at Ebene 3; a drawing's third level fits it."""
    meters = [(1, BOTH), (2, "Verbrauch"), (3, "Erzeugung")]
    assert fits(meters, STRUCTURES["9992000000183"], generation=True)


# --- bundles -----------------------------------------------------------------------------------


def test_every_bundle_must_fit_not_just_one() -> None:
    """V39: a household (`Z` Bezug, fits `...026`) and a PV bundle (`Z1` Zweirichtung with a
    generator) at the grid connection: the PV part does not fit `...026`, so it warns."""
    meters = [meter("Z", "Bezug", ["Bezug"], None),
              meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"], None)]  # fmt: skip
    body = draft("0" * 64, meters=meters, components=[{"kind": "G", "attached_to": "Z1"}])
    body["lbs"][0]["code"] = "9992000000026"
    found = topology_warnings(MesskonzeptDraft.model_validate(body), STRUCTURES)
    assert [f["code"] for f in found] == ["topology_lbs_mismatch"]


# --- the legend suffix -------------------------------------------------------------------------


def test_a_two_digit_generator_number_counts_as_g() -> None:
    """D4: `G12` is the legend's `G` (the number stripped whole, not one digit)."""
    read = ReadTopology.model_validate({
        "meters": [{"label": "Z1", "purpose": "Zweirichtung", "directions": ["Bezug"]}],
        "components": [{"kind": "G", "label": "G12", "attached_to": "Z1"}],
    })  # fmt: skip
    flagged = [f for f in check(read, LEGEND, [], []) if f["code"] == "label_not_in_legend"]
    assert flagged == []
