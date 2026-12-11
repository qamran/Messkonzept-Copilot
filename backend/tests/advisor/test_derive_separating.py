"""MKC-317: the derive step (MKC-37) fills the separating facts from the approved records.

Pinned interface (coordinator ruling for lane B, 02.12.2026: the new facts come from what
the approved records print):

- `RuleWhen` gets two conditions, `several_plants: bool | None` and
  `delimitation: bool | None` (read from the facts `pv.several_plants` and
  `pv.delimitation`; an answer is "yes" or "no").
- `derive_rules`, for a concept with PV and an `Erzeugung` meter (`generation_metered`
  true), reads the record's title as printed:
  - "Erzeugungsmessungen" (plural) gives `several_plants: true`; "Erzeugungsmessung"
    (singular) gives `several_plants: false`;
  - "ohne Abgrenzungsmessung" gives `delimitation: false`; any other "Abgrenzungsmessung"
    gives `delimitation: true`;
  - a title that says neither leaves the condition unset (the synthetic MKC-37 scenarios'
    rows stay as they are).
  - Decision 328 (MKC-365.2, the ruling of 11.12.2026 on finding 2; amends decision 122 (2)):
    a singular title with two or more `Erzeugung` meters (distinct labels) gives
    `several_plants: true`; Berlin's record 5 prints the singular over two generation meters.
    The plural and "names neither" stay as they were: a plural title with one meter is still
    `true`, a title naming neither stays unset.
- A concept without an own generation meter (2.x, "ohne Erzeugungsmessung") gets neither
  condition: its row is unchanged.
"""

from typing import Any

from mkc.advisor.derive import derive_rules
from mkc.advisor.rules import RuleWhen
from mkc.reference.lbs import load_lbs
from tests.advisor.conditional_fixtures import berlin_concept
from tests.advisor.scenarios import CATALOGUE
from tests.advisor.separating_fixtures import (
    B21,
    B22,
    B33,
    B42,
    B52,
    SEPARATING_CATALOGUE,
    SEPARATING_DERIVED,
    several_concept,
)


def when(concept: Any, rows: list[Any] | None = None) -> dict[str, Any]:
    rows = SEPARATING_DERIVED if rows is None else rows
    row = next(r for r in rows if r.concept_key == concept.record_key)
    return dict(row.when.conditions())


def derived_alone(concept: Any) -> dict[str, Any]:
    return when(concept, derive_rules([concept], load_lbs()))


def test_rule_when_takes_the_new_conditions() -> None:
    row = RuleWhen.model_validate({"several_plants": True, "delimitation": False})
    assert row.conditions() == {"several_plants": True, "delimitation": False}


def test_one_generation_meter_is_one_plant() -> None:
    conditions = when(B33)
    assert conditions["several_plants"] is False
    assert "delimitation" not in conditions


def test_generation_meters_with_a_delimitation_measurement() -> None:
    conditions = when(B42)
    assert (conditions["several_plants"], conditions["delimitation"]) == (True, True)


def test_generation_meters_without_a_delimitation_measurement() -> None:
    conditions = when(B52)
    assert (conditions["several_plants"], conditions["delimitation"]) == (True, False)


def test_the_three_rows_differ_in_the_new_conditions() -> None:
    keys = ("several_plants", "delimitation")
    pairs = [tuple(when(c).get(k) for k in keys) for c in (B33, B42, B52)]
    assert pairs == [(False, None), (True, True), (True, False)]


def test_the_other_conditions_stay_as_before() -> None:
    before = {
        "pv": True,
        "feed_in": "surplus",
        "generation_metered": True,
        "battery": True,
        "sve": False,
    }
    for concept in (B33, B42, B52):
        conditions = when(concept)
        assert {k: v for k, v in conditions.items() if k in before} == before


def test_no_generation_meter_rows_are_unchanged() -> None:
    expected = {
        "pv": True,
        "feed_in": "surplus",
        "generation_metered": False,
        "battery": True,
        "sve": False,
    }
    assert when(B21) == expected
    assert when(B22) == expected


def test_a_singular_title_over_two_generation_meters_is_several_plants() -> None:
    # Decision 328 (amends 122 (2)): this test was `test_the_title_decides_not_the_meters_drawn`
    # and pinned `several_plants: false` for the singular case below. Berlin's record 5 prints
    # "Erzeugungsmessung" over two generation meters (Z2a, Z2b), so two meters now decide.
    # One Erzeugung meter drawn, but the title says "Erzeugungsmessungen": the plural stays.
    plural = berlin_concept(
        901,
        "9.1",
        "Überschusseinspeisung mit Erzeugungsmessungen, ohne Abgrenzungsmessung",
        30,
        metered=True,
    )
    # Two Erzeugung meters drawn, but the title says "Erzeugungsmessung".
    singular = several_concept(
        902,
        "9.2",
        "Überschusseinspeisung mit Erzeugungsmessung und mit Speicher",
        31,
        delimitation=False,
        codes=["9992000000133"],
    )

    assert derived_alone(plural)["several_plants"] is True
    assert derived_alone(plural)["delimitation"] is False
    assert derived_alone(singular)["several_plants"] is True


def test_a_singular_title_over_one_generation_meter_stays_one_plant() -> None:
    one = berlin_concept(
        903, "9.3", "Überschusseinspeisung mit Erzeugungsmessung und mit Speicher", 32,
        metered=True,
    )  # fmt: skip
    assert derived_alone(one)["several_plants"] is False


def test_a_repeated_generation_meter_is_one_meter() -> None:
    # A stored body may hold an exact repeat of a meter (decision 309): one label, one meter.
    one = berlin_concept(
        904, "9.4", "Überschusseinspeisung mit Erzeugungsmessung und mit Speicher", 33,
        metered=True,
    )  # fmt: skip
    meters = [*one.body.meters, one.body.meters[-1]]
    repeated = one.model_copy(update={"body": one.body.model_copy(update={"meters": meters})})
    assert derived_alone(repeated)["several_plants"] is False


def test_two_generation_meters_under_a_title_naming_neither_stay_unset() -> None:
    neither = several_concept(
        905, "9.5", "Überschusseinspeisung mit Speicher", 34,
        delimitation=False, codes=["9992000000133"],
    )  # fmt: skip
    assert "several_plants" not in derived_alone(neither)


def test_a_title_naming_neither_leaves_the_conditions_unset() -> None:
    for row in derive_rules(CATALOGUE, load_lbs()):
        conditions = row.when.conditions()
        assert "several_plants" not in conditions, row.id
        assert "delimitation" not in conditions, row.id


def test_the_catalogue_derives_one_row_per_concept() -> None:
    assert sorted(r.concept_key for r in SEPARATING_DERIVED) == sorted(
        c.record_key for c in SEPARATING_CATALOGUE
    )
