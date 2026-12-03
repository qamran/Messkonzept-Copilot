"""MKC-315: concepts that fit only depending on unknown facts become conditional candidates.

Pinned interface, `mkc.advisor.match` (the development agent builds it):

- `Dependency(field: FactKey, value: str)`: one open fact a conditional candidate depends on
  and the answer it needs, in the follow-up question's option vocabulary
  (`mkc.advisor.questions`): `pv.feed_in` `"surplus" | "full"`; `pv.generation_metered` and
  `battery.present` `"yes" | "no"`; `battery.inverter` `"shared" | "separate"`;
  `sve.modul14a` `"1" | "2"`; `extra_households` (a question without options) `"0"` for the
  condition `false` and `"1 or more"` for `true`.
- `ConditionalConcept(RankedConcept)` adds `depends_on: list[Dependency]` (ordered as
  `FACT_KEYS`; one entry per open fact the concept's conditions need).
- `MatchResult.conditional: list[ConditionalConcept] = []`, ordered like `candidates` (score
  high first, then the concept number in natural order, then id); the score counts the
  conditions as for a candidate, the open ones included.
- `status`, `candidates` and `pending_review` keep their MKC-37 meaning: only concepts whose
  conditions all hold on known facts. A concept is a candidate or conditional, never both.

An **open fact** is one the advisor asks: a field of `required_questions(facts)`, plus
`battery.inverter` while `battery.present` is open (its question follows the answer "yes").
A condition on an open fact is the dependency; any other condition must hold as before (a
`None` value nobody asks still satisfies nothing, as in MKC-37). So a concept is conditional
when every condition on a known fact holds, at least one condition is on an open fact, and
it meets the rows' concept needs; a concept that contradicts a known fact never appears.
Only usable rows count: a concept with an own `needs_review` row is never conditional.
"""

import random
from typing import Any

from mkc.advisor.match import match
from tests.advisor.conditional_fixtures import (
    B22,
    B33,
    BERLIN,
    BERLIN_CATALOGUE,
    BERLIN_RULES,
    DERIVED,
    PROSE_AS_FILED,
    answered,
    production_facts,
)
from tests.advisor.scenarios import (
    CATALOGUE,
    ERZEUGUNG_UNGEMESSEN,
    OPERATOR,
    R_BEZUG,
    R_PV_METERED,
    RULES,
    facts,
    pv,
    rule,
)

GENERATION = "pv.generation_metered"


def conditional(result: Any) -> list[Any]:
    """`MatchResult.conditional`; read through `Any` so the red run fails per test."""
    return list(result.conditional)


def numbers(items: list[Any]) -> list[str]:
    return [c.number for c in items]


def depends(item: Any) -> list[tuple[str, str]]:
    return [(d.field, d.value) for d in item.depends_on]


def berlin(site: Any, rules: list[Any] | None = None) -> Any:
    return match(
        site, BERLIN, rules=BERLIN_RULES if rules is None else rules, concepts=BERLIN_CATALOGUE
    )


def ours(site: Any, rules: list[Any] | None = None) -> Any:
    return match(site, OPERATOR, rules=RULES if rules is None else rules, concepts=CATALOGUE)


# --- the production case of 02.12.2026 --------------------------------------------------------


def test_the_production_case_gives_conditional_candidates() -> None:
    result = berlin(production_facts())

    assert (result.status, result.candidates, result.pending_review) == ("none", [], [])
    shown = conditional(result)
    # MKC-317: 3.3 also needs one plant (its derived row), so it scores 7 to 2.2's 6.
    assert numbers(shown) == ["3.3", "2.2"]
    assert depends(shown[0]) == [(GENERATION, "yes"), ("pv.several_plants", "no")]
    assert depends(shown[1]) == [(GENERATION, "no")]


def test_a_conditional_candidate_carries_its_record_like_a_candidate() -> None:
    first, second = conditional(berlin(production_facts()))

    for item, record in ((first, B33), (second, B22)):  # MKC-317: rank order
        assert (item.concept_id, item.concept_key, item.title) == (
            record.id,
            record.concept_key,
            record.body.title,
        )
        assert (item.lbs_code, item.lbs_provenance) == (record.body.lbs[0].code, "stated")
        assert (item.document, item.page) == (record.document, record.body.source.page)
        assert item.rules != []


def test_a_concept_that_contradicts_a_known_fact_never_appears() -> None:
    result = berlin(production_facts())

    shown = {c.number for c in [*result.candidates, *conditional(result)]}
    assert "2.1" not in shown and "3.2" not in shown  # their rows need a shared inverter


def test_answering_the_open_questions_narrows_to_one_match() -> None:
    no_meter = berlin(answered(generation_metered=False, extra_households=0))
    meter = berlin(answered(generation_metered=True, extra_households=0))

    assert (no_meter.status, numbers(no_meter.candidates), conditional(no_meter)) == (
        "match",
        ["2.2"],
        [],
    )
    assert (meter.status, numbers(meter.candidates), conditional(meter)) == (
        "match",
        ["3.3"],
        [],
    )


def test_the_generation_meter_alone_decides_the_production_case() -> None:
    # No row has an `extra_households` condition: the households answer is not what matches.
    site = production_facts(
        pv={"kwp": None, "feed_in": "surplus", "generation_metered": False},
        unknown=["pv.kwp", "extra_households"],
    )
    result = berlin(site)

    assert (result.status, numbers(result.candidates), conditional(result)) == (
        "match",
        ["2.2"],
        [],
    )


def test_a_concept_waiting_for_review_is_never_conditional() -> None:
    # `rules.yaml` as filed: 2.2's prose row is `needs_review`.
    rules = [*DERIVED, *PROSE_AS_FILED]

    open_ = berlin(production_facts(), rules)
    done = berlin(answered(generation_metered=False), rules)

    assert numbers(conditional(open_)) == ["3.3"]
    assert (done.status, done.candidates, conditional(done)) == ("none", [], [])
    assert done.pending_review == [f"{BERLIN}:2.2"]


# --- the synthetic catalogue ----------------------------------------------------------------


def test_known_facts_that_all_hold_still_give_a_match() -> None:
    result = ours(facts(pv=pv(), battery={"present": True, "inverter": "shared"}))

    assert (result.status, numbers(result.candidates), conditional(result)) == (
        "match",
        ["4"],
        [],
    )


def test_candidates_and_conditional_concepts_side_by_side() -> None:
    # A general PV row (C2, C4, C8 have its code and a G) holds on the known facts; C3 fits
    # R_PV_METERED only if the open generation meter is "yes". Both lists are filled.
    general = rule("pv-allgemein", {"pv": True}, [ERZEUGUNG_UNGEMESSEN], {"components": ["G"]})
    site = facts(pv=pv(generation_metered=None), unknown=[GENERATION])

    result = ours(site, [general, R_PV_METERED])

    assert (result.status, numbers(result.candidates)) == ("ambiguous", ["2", "4", "8"])
    shown = conditional(result)
    assert [(c.number, depends(c)) for c in shown] == [("3", [(GENERATION, "yes")])]


def test_an_unknown_generation_meter_gives_both_kinds_of_concept() -> None:
    result = ours(facts(pv=pv(generation_metered=None), unknown=[GENERATION]))

    assert (result.status, result.candidates) == ("none", [])
    shown = conditional(result)
    # R_PV has 5 conditions (C2, C8), R_PV_METERED 4 (C3); C4 needs a battery the site lacks.
    assert numbers(shown) == ["2", "8", "3"]
    assert [depends(c) for c in shown] == [
        [(GENERATION, "no")],
        [(GENERATION, "no")],
        [(GENERATION, "yes")],
    ]
    assert [c.score for c in shown] == [5, 5, 4]


def test_a_value_nobody_asks_is_not_an_open_fact() -> None:
    # The dev scenario `pv-generation-meter-unknown`: None, but not listed unknown, so
    # `required_questions` does not ask it and nothing can depend on it.
    result = ours(facts(pv=pv(generation_metered=None)))

    assert (result.status, result.candidates, conditional(result)) == ("none", [], [])


def test_an_unknown_battery_depends_on_the_battery_and_its_inverter() -> None:
    result = ours(facts(pv=pv(), unknown=["battery.present"]))

    assert (result.status, result.candidates) == ("none", [])
    shown = conditional(result)
    assert numbers(shown) == ["4", "2", "8"]
    assert depends(shown[0]) == [("battery.present", "yes"), ("battery.inverter", "shared")]
    assert depends(shown[1]) == [("battery.present", "no")]
    assert depends(shown[2]) == [("battery.present", "no")]


def test_an_absent_battery_is_a_known_fact() -> None:
    # No battery and nothing listed: C4's battery rows contradict it.
    result = ours(facts(pv=pv(generation_metered=None), unknown=[GENERATION]))

    assert "4" not in numbers(conditional(result))


def test_no_pv_contradicts_every_pv_row() -> None:
    result = ours(facts(unknown=["extra_households"]))

    assert (result.status, numbers(result.candidates)) == ("match", ["1"])
    assert conditional(result) == []


def test_an_unknown_module_depends_on_the_module() -> None:
    result = ours(facts(sve=[{"type": "heat_pump", "modul14a": None}]))

    assert (result.status, result.candidates) == ("none", [])
    shown = conditional(result)
    assert numbers(shown) == ["5"]
    assert depends(shown[0]) == [("sve.modul14a", "2")]


def test_unknown_households_depend_on_the_count() -> None:
    with_extra = rule("mehrere", {"extra_households": True}, R_BEZUG.lbs)
    without = rule("einer", {"extra_households": False}, R_BEZUG.lbs)
    site = facts(unknown=["extra_households"])

    more = conditional(ours(site, [with_extra]))
    none = conditional(ours(site, [without]))

    assert [(c.number, depends(c)) for c in more] == [("1", [("extra_households", "1 or more")])]
    assert [(c.number, depends(c)) for c in none] == [("1", [("extra_households", "0")])]


def test_a_needs_review_row_never_makes_a_concept_conditional() -> None:
    pending = rule(
        "pv-pending", {"pv": True, "generation_metered": False}, R_BEZUG.lbs, status="needs_review"
    )
    site = facts(pv=pv(generation_metered=None), unknown=[GENERATION])

    result = match(site, OPERATOR, rules=[pending], concepts=CATALOGUE)

    assert conditional(result) == []


def test_conditional_candidates_are_deterministic() -> None:
    site = facts(pv=pv(), unknown=["battery.present"])
    first = ours(site)
    rng = random.Random(315)
    for _ in range(5):
        rules, concepts = list(RULES), list(CATALOGUE)
        rng.shuffle(rules)
        rng.shuffle(concepts)
        again = match(site, OPERATOR, rules=rules, concepts=concepts)
        assert again.model_dump() == first.model_dump()
