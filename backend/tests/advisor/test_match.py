"""MKC-37: deterministic matching, `match(facts, operator_id, *, rules, concepts)`.

Pinned (`mkc.advisor.match`):

- `Concept(id: int, concept_key: str, body: MesskonzeptDraft)`: one approved catalogue record.
- `RankedConcept`: `concept_id`, `concept_key`, `number`, `title`, `lbs_code`,
  `lbs_provenance` ("stated" | "inferred", copied from the concept's `lbs` entry), `score`,
  `rules: list[MatchedRule]` (the usable rules the concept satisfies, sorted by id),
  `document`, `page`.
- `MatchedRule(id, status, provenance)`: the rule's own `status` and `Provenance`, so the
  advisor can say "machine-verified" honestly (new ruling 1 (e)).
  `lbs_code` is the first of the concept's `lbs` codes that is in a satisfied rule's `lbs`.
- `MatchResult(status: "match" | "ambiguous" | "none", candidates: list[RankedConcept])`:
  `match` is exactly one top candidate; `ambiguous` is two or more tied at the top score, and
  `candidates` holds every candidate, tied ones included; `none` has `candidates == []`.
- `match` is pure: no database, no model; only usable rules count (`derived`,
  `machine_verified`, `human_verified`; a `needs_review` row never); only the concepts of
  `operator_id` count; an out-of-scope site is `none`. The rule semantics and the ordering
  are in `tests/advisor/scenarios.py`.
"""

import random

import pytest

from mkc.advisor.facts import ScopeNote
from mkc.advisor.match import MatchResult, match
from tests.advisor.scenarios import (
    C2,
    C4,
    CATALOGUE,
    DEV_SCENARIOS,
    ERZEUGUNG_UNGEMESSEN,
    OPERATOR,
    OTHER_OPERATOR,
    R_BEZUG,
    R_PV_BATTERY,
    RULES,
    facts,
    pv,
    rule,
)


def _numbers(result: MatchResult) -> list[str]:
    return [c.number for c in result.candidates]


@pytest.mark.parametrize(
    ("facts_", "status", "numbers"),
    [pytest.param(f, s, n, id=name) for name, f, s, n in DEV_SCENARIOS],
)
def test_dev_scenarios(facts_, status: str, numbers: list[str]) -> None:
    result = match(facts_, OPERATOR, rules=RULES, concepts=CATALOGUE)

    assert result.status == status
    assert _numbers(result) == numbers


def test_no_match_returns_none_status() -> None:
    site = facts(pv=pv(), battery={"present": True, "inverter": "separate"})

    result = match(site, OPERATOR, rules=RULES, concepts=CATALOGUE)

    assert result.status == "none"
    assert result.candidates == []


def test_two_equal_candidates_returns_ambiguous() -> None:
    result = match(facts(pv=pv()), OPERATOR, rules=RULES, concepts=CATALOGUE)

    assert result.status == "ambiguous"
    assert _numbers(result) == ["2", "8"]
    assert result.candidates[0].score == result.candidates[1].score


def test_same_input_same_output() -> None:
    rng = random.Random(37)
    for _name, site, *_expected in DEV_SCENARIOS:
        first = match(site, OPERATOR, rules=RULES, concepts=CATALOGUE)
        rules, concepts = list(RULES), list(CATALOGUE)
        for _ in range(5):
            rng.shuffle(rules)
            rng.shuffle(concepts)
            again = match(site, OPERATOR, rules=rules, concepts=concepts)
            assert again == first
            assert again.model_dump() == first.model_dump()


def test_more_specific_rule_ranks_first_and_is_a_match() -> None:
    general = rule("pv-allgemein", {"pv": True}, [ERZEUGUNG_UNGEMESSEN], {"components": ["G"]})
    specific = rule(
        "pv-mit-speicher",
        {"pv": True, "battery": True},
        [ERZEUGUNG_UNGEMESSEN],
        {"components": ["G", "B"]},
    )
    site = facts(pv=pv(), battery={"present": True, "inverter": "shared"})

    result = match(site, OPERATOR, rules=[general, specific], concepts=[C2, C4])

    assert result.status == "match"
    assert _numbers(result) == ["4", "2"]
    assert result.candidates[0].score == 2
    assert result.candidates[1].score == 1
    assert [r.id for r in result.candidates[0].rules] == ["pv-allgemein", "pv-mit-speicher"]
    assert [r.id for r in result.candidates[1].rules] == ["pv-allgemein"]


def test_needs_review_rules_are_ignored() -> None:
    pending = rule("bezug", {"pv": False, "sve": False}, R_BEZUG.lbs, status="needs_review")

    result = match(facts(), OPERATOR, rules=[pending], concepts=CATALOGUE)

    assert result.status == "none"
    assert result.candidates == []


@pytest.mark.parametrize("status", ["derived", "machine_verified", "human_verified"])
def test_usable_rule_statuses_match(status: str) -> None:
    usable = rule("bezug", {"pv": False, "sve": False}, R_BEZUG.lbs, status=status)

    result = match(facts(), OPERATOR, rules=[usable], concepts=CATALOGUE)

    assert result.status == "match"
    assert [(r.id, r.status) for r in result.candidates[0].rules] == [("bezug", status)]


def test_ranked_concept_carries_the_rule_provenance() -> None:
    site = facts(pv=pv(), battery={"present": True, "inverter": "shared"})

    top = match(site, OPERATOR, rules=RULES, concepts=CATALOGUE).candidates[0]

    assert [r.id for r in top.rules] == [R_PV_BATTERY.id]
    assert top.rules[0].status == "machine_verified"
    assert top.rules[0].provenance == R_PV_BATTERY.provenance
    assert top.rules[0].provenance.drafted_by == "openrouter:a/cheap"
    assert top.rules[0].provenance.checked_by == "anthropic:c-haiku"


def test_only_the_operators_concepts_count() -> None:
    ours = match(facts(), OPERATOR, rules=RULES, concepts=CATALOGUE)
    theirs = match(
        facts(operator_id=OTHER_OPERATOR), OTHER_OPERATOR, rules=RULES, concepts=CATALOGUE
    )

    assert [c.concept_id for c in ours.candidates] == [101]
    assert [c.concept_id for c in theirs.candidates] == [201]


def test_out_of_scope_site_is_none() -> None:
    note = ScopeNote(reason="commercial", message="Not covered, clarify with the operator.")

    result = match(facts(out_of_scope=[note]), OPERATOR, rules=RULES, concepts=CATALOGUE)

    assert result.status == "none"
    assert result.candidates == []


def test_unknown_battery_satisfies_no_battery_condition() -> None:
    site = facts(pv=pv(), unknown=["battery.present"])

    result = match(site, OPERATOR, rules=RULES, concepts=CATALOGUE)

    assert result.status == "none"


def test_extra_households_condition() -> None:
    with_extra = rule("mehrere", {"extra_households": True}, R_BEZUG.lbs)
    without = rule("einer", {"extra_households": False}, R_BEZUG.lbs)

    two = match(facts(extra_households=1), OPERATOR, rules=[with_extra], concepts=CATALOGUE)
    one = match(facts(extra_households=0), OPERATOR, rules=[without], concepts=CATALOGUE)
    unknown = match(facts(), OPERATOR, rules=[with_extra, without], concepts=CATALOGUE)

    assert _numbers(two) == ["1"]
    assert _numbers(one) == ["1"]
    assert unknown.status == "none"


def test_ranked_concept_carries_lbs_provenance_and_source() -> None:
    metered = match(
        facts(pv=pv(generation_metered=True)), OPERATOR, rules=RULES, concepts=CATALOGUE
    )
    plain = match(facts(), OPERATOR, rules=RULES, concepts=CATALOGUE)

    top = metered.candidates[0]
    assert (top.concept_id, top.concept_key, top.title) == (
        103,
        "musterstadt-netz:3",
        "PV Überschuss mit Erzeugungszähler",
    )
    assert (top.lbs_code, top.lbs_provenance) == ("9992000000133", "inferred")
    assert (top.document, top.page) == ("d" * 64, 5)
    assert plain.candidates[0].lbs_provenance == "stated"


def test_concept_needs_filter_meters_and_components() -> None:
    needs_battery = rule("speicher", {"pv": True}, [ERZEUGUNG_UNGEMESSEN], {"components": ["B"]})
    forbids_battery = rule(
        "ohne-speicher", {"pv": True}, [ERZEUGUNG_UNGEMESSEN], {"no_components": ["B"]}
    )
    site = facts(pv=pv())

    assert _numbers(match(site, OPERATOR, rules=[needs_battery], concepts=CATALOGUE)) == ["4"]
    assert _numbers(match(site, OPERATOR, rules=[forbids_battery], concepts=CATALOGUE)) == [
        "2",
        "8",
    ]
