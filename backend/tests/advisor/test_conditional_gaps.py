"""MKC-315 mutation pass (test agent): gaps the first tests left open in the conditional
matcher and the recommendation's answers. Each test names the mutant it kills."""

from typing import Any

from mkc.advisor.derive import derive_rules
from mkc.advisor.explain import recommend
from mkc.advisor.match import match
from mkc.advisor.rules import Rule
from mkc.reference.lbs import load_lbs
from tests.advisor.conditional_fixtures import (
    BERLIN,
    BERLIN_CATALOGUE,
    BERLIN_RULES,
    DERIVED,
    PROSE_AS_FILED,
    production_facts,
)
from tests.advisor.scenarios import (
    C8,
    CATALOGUE,
    ERZEUGUNG_UNGEMESSEN,
    HINTERSCHALTUNG,
    OPERATOR,
    RULES,
    VERBRAUCH,
    facts,
    pv,
    rule,
)

GENERATION = "pv.generation_metered"


def depends(item: Any) -> list[tuple[str, str]]:
    return [(d.field, d.value) for d in item.depends_on]


def by_number(items: list[Any]) -> dict[str, Any]:
    return {c.number: c for c in items}


def test_a_battery_no_with_an_inverter_need_is_never_conditional() -> None:
    # M7, M19: a row that needs no battery and an inverter can never hold.
    impossible = rule(
        "kein-speicher-gemeinsam",
        {"pv": True, "battery": False, "battery_inverter": "shared"},
        [ERZEUGUNG_UNGEMESSEN],
    )
    site = facts(pv=pv(), unknown=["battery.present"])

    result = match(site, OPERATOR, rules=[impossible], concepts=CATALOGUE)

    assert (result.status, result.candidates, result.conditional) == ("none", [], [])


def test_between_equal_rows_the_one_with_fewer_answers_wins() -> None:
    # M13: both rows have two conditions; "a" needs two answers, "b" one.
    a = rule("a", {"feed_in": "surplus", "generation_metered": False}, [ERZEUGUNG_UNGEMESSEN])
    b = rule("b", {"pv": True, "generation_metered": True}, [ERZEUGUNG_UNGEMESSEN])
    site = facts(pv=pv(feed_in=None, generation_metered=None), unknown=[GENERATION])

    shown = by_number(match(site, OPERATOR, rules=[a, b], concepts=CATALOGUE).conditional)

    assert depends(shown["2"]) == [(GENERATION, "yes")]


def test_the_row_with_more_conditions_wins() -> None:
    # M14: the conditional concept takes its most specific row, as a candidate does.
    a = rule("a", {"pv": True, "generation_metered": False}, [ERZEUGUNG_UNGEMESSEN])
    b = rule("b", {"pv": True, "sve": False, "generation_metered": True}, [ERZEUGUNG_UNGEMESSEN])
    site = facts(pv=pv(generation_metered=None), unknown=[GENERATION])

    shown = by_number(match(site, OPERATOR, rules=[a, b], concepts=CATALOGUE).conditional)

    assert depends(shown["2"]) == [(GENERATION, "yes")]
    assert shown["2"].score == 3


def test_a_bound_concept_lists_its_answers_in_fact_order() -> None:
    # M17: C8's derived row needs the meter, its prose row the feed-in; the rows come in
    # that order, the dependencies in FACT_KEYS order (feed-in first).
    drafted = rule("c8-prose", {"feed_in": "surplus"}, [ERZEUGUNG_UNGEMESSEN])
    raw: dict[str, Any] = drafted.model_dump() | {
        "concept_key": C8.concept_key,
        "status": "machine_verified",
    }
    raw["provenance"] |= {
        "drafted_by": "openrouter:a/cheap",
        "checked_by": "anthropic:c-haiku",
        "citation": {"document": "d" * 64, "page": 10, "quote": "Überschuss"},
    }
    prose = Rule.model_validate(raw)
    derived = [r for r in derive_rules(CATALOGUE, load_lbs()) if r.concept_key == C8.concept_key]
    site = facts(pv=pv(feed_in=None, generation_metered=None), unknown=[GENERATION])

    shown = by_number(
        match(site, OPERATOR, rules=[*derived, prose], concepts=CATALOGUE).conditional
    )

    assert depends(shown["8"]) == [("pv.feed_in", "surplus"), (GENERATION, "no")]


def test_a_bound_conditional_concept_scores_all_its_conditions() -> None:
    # M20: derived (5) and prose (1) conditions, the open one included. MKC-317: 3.3's
    # derived row also says one plant (`several_plants: false`), so 3.3 scores 7, first.
    result = match(production_facts(), BERLIN, rules=BERLIN_RULES, concepts=BERLIN_CATALOGUE)

    assert [(c.number, c.score) for c in result.conditional] == [("3.3", 7), ("2.2", 6)]


def test_the_households_question_names_where_each_count_leads() -> None:
    # E1, E15: the households question has no options; its answers are "0", then "1 or more".
    more = rule("mehrere", {"extra_households": True}, [VERBRAUCH])
    none = rule("einer", {"extra_households": False}, [HINTERSCHALTUNG])
    rec = recommend(facts(unknown=["extra_households"]), rules=[more, none], concepts=CATALOGUE)

    [question] = [q for q in rec.questions if q.field == "extra_households"]
    assert [(a.answer, a.record_keys) for a in question.answers] == [
        ("0", [f"{OPERATOR}:5"]),
        ("1 or more", [f"{OPERATOR}:1"]),
    ]


def test_each_question_names_only_the_concepts_that_depend_on_its_fact() -> None:
    # E3: the battery and the meter questions both answer yes or no.
    site = facts(pv=pv(generation_metered=None), unknown=[GENERATION, "battery.present"])
    rec = recommend(site, rules=RULES, concepts=CATALOGUE)

    answers = {
        q.field: [(a.answer, a.record_keys) for a in q.answers]
        for q in rec.questions
        if q.kind == "unknown_fact"
    }
    assert [c.number for c in rec.conditional] == ["4", "2", "8", "3"]
    assert answers["battery.present"] == [
        ("yes", [f"{OPERATOR}:4"]),
        ("no", [f"{OPERATOR}:2", f"{OPERATOR}:8"]),
    ]
    assert answers[GENERATION] == [
        ("yes", [f"{OPERATOR}:3"]),
        ("no", [f"{OPERATOR}:4", f"{OPERATOR}:2", f"{OPERATOR}:8"]),
    ]


def _bound(concept_key: str, when: dict[str, Any], needs: dict[str, Any] | None = None) -> Rule:
    """A machine-verified prose row bound to `concept_key`."""
    drafted = rule("prose", when, [ERZEUGUNG_UNGEMESSEN], needs)
    raw: dict[str, Any] = drafted.model_dump() | {
        "concept_key": concept_key,
        "status": "machine_verified",
    }
    raw["provenance"] |= {
        "drafted_by": "openrouter:a/cheap",
        "checked_by": "anthropic:c-haiku",
        "citation": {"document": "d" * 64, "page": 10, "quote": "Überschuss"},
    }
    return Rule.model_validate(raw)


def test_two_rows_needing_different_answers_never_hold() -> None:
    # M6: C8's derived row needs no generation meter, this prose row one.
    derived = [r for r in derive_rules(CATALOGUE, load_lbs()) if r.concept_key == C8.concept_key]
    prose = _bound(C8.concept_key, {"generation_metered": True})
    site = facts(pv=pv(generation_metered=None), unknown=[GENERATION])

    result = match(site, OPERATOR, rules=[*derived, prose], concepts=CATALOGUE)

    assert "8" not in [c.number for c in [*result.candidates, *result.conditional]]


def test_a_bound_row_whose_needs_the_drawing_lacks_never_makes_it_conditional() -> None:
    # M9: the prose row needs a battery in the drawing; C8 has none.
    derived = [r for r in derive_rules(CATALOGUE, load_lbs()) if r.concept_key == C8.concept_key]
    prose = _bound(C8.concept_key, {"feed_in": "surplus"}, {"components": ["B"]})
    site = facts(pv=pv(feed_in=None), unknown=[])

    result = match(site, OPERATOR, rules=[*derived, prose], concepts=CATALOGUE)

    assert "8" not in [c.number for c in [*result.candidates, *result.conditional]]


def test_a_held_back_concept_with_an_open_fact_is_not_pending() -> None:
    # M10: as filed, 2.2 waits for review, but its rows still need the open meter: it is
    # neither pending nor conditional until the meter is answered.
    result = match(
        production_facts(), BERLIN, rules=[*DERIVED, *PROSE_AS_FILED], concepts=BERLIN_CATALOGUE
    )

    assert result.pending_review == []
    assert [c.number for c in result.conditional] == ["3.3"]


def test_a_conditional_result_says_when_other_concepts_wait_for_review() -> None:
    # E6: C2 waits for review (its prose row), C8 depends on the open households.
    keys = {f"{OPERATOR}:2", f"{OPERATOR}:8"}
    derived = [r for r in derive_rules(CATALOGUE, load_lbs()) if r.concept_key in keys]
    held = _bound(f"{OPERATOR}:2", {"feed_in": "surplus"}).model_copy(
        update={"id": "c2-prose", "status": "needs_review"}
    )
    households = _bound(f"{OPERATOR}:8", {"extra_households": True})
    rec = recommend(
        facts(pv=pv(), unknown=["extra_households"]),
        rules=[*derived, held, households],
        concepts=CATALOGUE,
    )

    assert rec.status == "conditional"
    assert [c.number for c in rec.conditional] == ["8"]
    assert "wait for a rule review" in rec.explanation


def test_the_explanation_lists_conditional_concepts_in_rank_order() -> None:
    # E14: in rank order, as on the card. MKC-317: 3.3 (score 7) before 2.2 (6).
    rec = recommend(production_facts(), rules=BERLIN_RULES, concepts=BERLIN_CATALOGUE)

    assert rec.explanation.index("Messkonzept 3.3") < rec.explanation.index("Messkonzept 2.2")
