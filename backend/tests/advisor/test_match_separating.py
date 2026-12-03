"""MKC-317: the 'yes' case ends in one recommendation per answer (Messkonzept 3.3, 4.2, 5.2).

The production case of 02.12.2026: PV surplus, a battery on its own inverter, an own
generation meter "yes". Today 3.3, 4.2 and 5.2 come out `ambiguous` ("ask the operator").
With the new facts (`test_separating_facts.py`) and the derived conditions
(`test_derive_separating.py`) the advisor asks "several generation plants?" and then
"delimitation measurement?", and each answer combination the questions or the edit form can
reach gives exactly one concept.

Pinned on top of MKC-315's interface (`test_match_conditional.py`):

- a dependency on a new fact uses the yes/no vocabulary: `pv.several_plants` and
  `pv.delimitation` `"yes"` or `"no"`;
- the explainer names the new facts `FACT_NAMES["pv.several_plants"] == "several generation
  plants"` and `FACT_NAMES["pv.delimitation"] == "delimitation measurement"` (the frontend
  card uses the same names).
"""

from typing import Any

import pytest

from mkc.advisor.explain import FACT_NAMES, check_citations, condition_text, recommend
from mkc.advisor.match import match
from tests.advisor.conditional_fixtures import production_facts
from tests.advisor.separating_fixtures import (
    BERLIN,
    CONCEPT_33,
    CONCEPT_42,
    CONCEPT_52,
    DELIMITATION,
    GENERATION,
    SEPARATING_CATALOGUE,
    SEPARATING_RULES,
    SEVERAL,
    yes_case,
)


def berlin(site: Any) -> Any:
    return match(site, BERLIN, rules=SEPARATING_RULES, concepts=SEPARATING_CATALOGUE)


def advise(site: Any) -> Any:
    return recommend(site, rules=SEPARATING_RULES, concepts=SEPARATING_CATALOGUE)


def numbers(items: list[Any]) -> list[str]:
    return [c.number for c in items]


def depends(item: Any) -> list[tuple[str, str]]:
    return [(d.field, d.value) for d in item.depends_on]


def by_number(items: list[Any]) -> dict[str, list[tuple[str, str]]]:
    return {c.number: depends(c) for c in items}


ANSWERS = [
    ({"several_plants": False}, "3.3"),
    ({"several_plants": True, "delimitation": True}, "4.2"),
    ({"several_plants": True, "delimitation": False}, "5.2"),
]
"""Every combination the questions reach, and the one concept it must give."""

ALL_COMBINATIONS = [
    *ANSWERS,
    ({"several_plants": False, "delimitation": True}, "3.3"),
    ({"several_plants": False, "delimitation": False}, "3.3"),
]
"""Also what the edit form can reach (a delimitation answer with one plant changes nothing)."""


# --- the matcher -----------------------------------------------------------------------------


@pytest.mark.parametrize("listed", [False, True], ids=["not-listed", "listed"])
def test_the_yes_case_is_no_longer_ambiguous(listed: bool) -> None:
    result = berlin(yes_case(listed=listed))

    assert result.status == "none"
    assert result.candidates == []
    assert numbers(result.conditional) == ["4.2", "5.2", "3.3"]


def test_the_yes_case_depends_on_the_new_answers() -> None:
    result = berlin(yes_case())

    assert by_number(result.conditional) == {
        "4.2": [(SEVERAL, "yes"), (DELIMITATION, "yes")],
        "5.2": [(SEVERAL, "yes"), (DELIMITATION, "no")],
        "3.3": [(SEVERAL, "no")],
    }


@pytest.mark.parametrize(("pv", "number"), ALL_COMBINATIONS)
def test_each_answer_gives_one_match(pv: dict[str, bool], number: str) -> None:
    result = berlin(yes_case(**pv))

    assert result.status == "match"
    assert numbers(result.candidates) == [number]
    assert result.conditional == []
    assert result.pending_review == []


def test_several_plants_leave_the_delimitation_open() -> None:
    result = berlin(yes_case(several_plants=True))

    assert result.status == "none"
    assert result.candidates == []
    assert by_number(result.conditional) == {
        "4.2": [(DELIMITATION, "yes")],
        "5.2": [(DELIMITATION, "no")],
    }


def test_the_shared_inverter_concepts_never_appear() -> None:
    sites = [yes_case(), yes_case(several_plants=True)] + [yes_case(**pv) for pv, _ in ANSWERS]
    for site in sites:
        result = berlin(site)
        shown = numbers(result.candidates) + numbers(result.conditional)
        assert not {"2.1", "3.2", "4.1", "5.1"} & set(shown)


def test_an_open_generation_meter_names_every_path() -> None:
    result = berlin(production_facts())

    assert result.candidates == []
    assert by_number(result.conditional) == {
        "4.2": [(GENERATION, "yes"), (SEVERAL, "yes"), (DELIMITATION, "yes")],
        "5.2": [(GENERATION, "yes"), (SEVERAL, "yes"), (DELIMITATION, "no")],
        "3.3": [(GENERATION, "yes"), (SEVERAL, "no")],
        "2.2": [(GENERATION, "no")],
    }


@pytest.mark.parametrize(
    ("several", "expected"),
    [
        (False, {"3.3": [(GENERATION, "yes")], "2.2": [(GENERATION, "no")]}),
        (
            True,
            {
                "4.2": [(GENERATION, "yes"), (DELIMITATION, "yes")],
                "5.2": [(GENERATION, "yes"), (DELIMITATION, "no")],
                "2.2": [(GENERATION, "no")],
            },
        ),
    ],
    ids=["one-plant-stated", "several-stated"],
)
def test_a_stated_plant_count_is_not_reopened_by_an_open_meter(
    several: bool, expected: dict[str, list[tuple[str, str]]]
) -> None:
    # A nested fact opens with its parent only while it is unknown (`None`): a stated answer
    # still contradicts the concepts that need the other one.
    pv = {"kwp": None, "feed_in": "surplus", "generation_metered": None, "several_plants": several}
    result = berlin(production_facts(pv=pv))

    assert result.candidates == []
    assert by_number(result.conditional) == expected


def test_the_no_case_still_gives_2_2() -> None:
    # A pin: green before MKC-317 and after.
    result = berlin(yes_case(generation_metered=False))

    assert result.status == "match"
    assert numbers(result.candidates) == ["2.2"]
    assert result.conditional == []


# --- the explainer -------------------------------------------------------------------------


def test_the_yes_case_recommendation_asks_instead_of_ambiguous() -> None:
    rec = advise(yes_case())

    assert rec.status == "conditional"
    assert rec.concepts == []
    kinds = [q.kind for q in rec.questions]
    assert "ambiguous" not in kinds
    assert "no_match" not in kinds
    check_citations(rec, SEPARATING_CATALOGUE)


def test_the_several_plants_question_says_where_each_answer_leads() -> None:
    rec = advise(yes_case())

    question = next(q for q in rec.questions if q.field == SEVERAL)
    assert question.kind == "unknown_fact"
    assert [(a.answer, a.record_keys) for a in question.answers] == [
        ("yes", [CONCEPT_42, CONCEPT_52]),
        ("no", [CONCEPT_33]),
    ]
    assert all(q.field != DELIMITATION for q in rec.questions)


def test_the_delimitation_question_says_where_each_answer_leads() -> None:
    rec = advise(yes_case(several_plants=True))

    question = next(q for q in rec.questions if q.field == DELIMITATION)
    assert [(a.answer, a.record_keys) for a in question.answers] == [
        ("yes", [CONCEPT_42]),
        ("no", [CONCEPT_52]),
    ]
    assert numbers(rec.conditional) == ["4.2", "5.2"]
    check_citations(rec, SEPARATING_CATALOGUE)


@pytest.mark.parametrize(("pv", "number"), ANSWERS)
def test_each_answer_gives_one_recommendation(pv: dict[str, bool], number: str) -> None:
    rec = advise(yes_case(**pv))

    assert rec.status == "match"
    assert numbers(rec.concepts) == [number]
    assert rec.conditional == []
    assert [q for q in rec.questions if q.kind in ("ambiguous", "unknown_fact")] == []
    assert f"Messkonzept {number}" in rec.explanation
    check_citations(rec, SEPARATING_CATALOGUE)


def test_the_new_facts_have_names() -> None:
    assert FACT_NAMES[SEVERAL] == "several generation plants"  # type: ignore[index]
    assert FACT_NAMES[DELIMITATION] == "delimitation measurement"  # type: ignore[index]


def test_the_condition_text_names_the_new_facts() -> None:
    rec = advise(yes_case())

    texts = {c.number: condition_text(c.depends_on) for c in rec.conditional}
    assert texts["3.3"] == "if several generation plants is no"
    assert texts["4.2"] == "if several generation plants is yes and delimitation measurement is yes"
