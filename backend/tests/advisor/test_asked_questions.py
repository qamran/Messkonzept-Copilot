"""MKC-317.2 (coordinator ruling 2, feature 52, decision 121): the several-plants and
delimitation questions are asked only when they change the result.

`required_questions(facts)` lists the candidate questions (the plant count at every PV with
an own generation meter, `test_separating_facts.py`); `mkc.advisor.match.asked_questions`
keeps a `RESULT_GATED` one only when a conditional concept depends on its fact (or on a fact
nested under it). The explainer's open questions and its "may change" sentence use the
asked list; `site_questions` (the `/questions` route) reads the database only when a gated
question is a candidate.
"""

from typing import Any

import pytest

from mkc.advisor.explain import recommend
from mkc.advisor.facts import FactKey, SiteFacts
from mkc.advisor.match import asked_questions, match, site_questions
from mkc.advisor.questions import RESULT_GATED
from tests.advisor.conditional_fixtures import production_facts
from tests.advisor.scenarios import CATALOGUE, OPERATOR, RULES, facts, pv
from tests.advisor.separating_fixtures import (
    DELIMITATION,
    GENERATION,
    SEPARATING_CATALOGUE,
    SEPARATING_RULES,
    SEVERAL,
    yes_case,
)

PARENT: dict[FactKey, FactKey] = {
    "pv.several_plants": "pv.generation_metered",
    "pv.delimitation": "pv.several_plants",
    "battery.inverter": "battery.present",
}
"""A nested fact and the question it waits for."""


def _metered_site(**extra: Any) -> SiteFacts:
    return facts(pv=pv(generation_metered=True) | extra)


def _asked_at(site: SiteFacts, rules: Any, concepts: Any) -> list[str]:
    result = match(site, site.operator_id, rules=rules, concepts=concepts)
    return [q.field for q in asked_questions(site, result)]


def test_the_gated_questions_are_the_two_new_facts() -> None:
    assert {SEVERAL, DELIMITATION} == RESULT_GATED


def test_an_operator_whose_concepts_do_not_use_it_is_not_asked() -> None:
    # The MKC-37 scenarios: concept 3 has an own generation meter but no plant count.
    site = _metered_site()

    assert _asked_at(site, RULES, CATALOGUE) == []
    assert match(site, OPERATOR, rules=RULES, concepts=CATALOGUE).status == "match"


@pytest.mark.parametrize("listed", [False, True], ids=["not-listed", "listed"])
def test_a_listed_plant_count_is_not_asked_either(listed: bool) -> None:
    site = _metered_site()
    if listed:
        site = site.model_copy(update={"unknown": [SEVERAL, DELIMITATION]})

    assert _asked_at(site, RULES, CATALOGUE) == []


def test_the_recommendation_has_no_open_question_there() -> None:
    rec = recommend(_metered_site(), rules=RULES, concepts=CATALOGUE)

    assert rec.status == "match"
    assert [q for q in rec.questions if q.kind == "unknown_fact"] == []
    assert "may change" not in rec.explanation


def test_the_separating_operator_is_asked() -> None:
    assert _asked_at(yes_case(), SEPARATING_RULES, SEPARATING_CATALOGUE) == [SEVERAL]
    assert _asked_at(yes_case(several_plants=True), SEPARATING_RULES, SEPARATING_CATALOGUE) == [
        DELIMITATION
    ]


def test_the_separating_recommendation_asks_the_plant_count() -> None:
    rec = recommend(yes_case(), rules=SEPARATING_RULES, concepts=SEPARATING_CATALOGUE)

    assert [q.field for q in rec.questions if q.kind == "unknown_fact"] == [SEVERAL]


def test_a_nested_dependency_keeps_its_parent_question() -> None:
    # Only a delimitation condition (no plant count) still needs the plant count asked
    # first: the delimitation question comes after "several plants: yes".
    [r42] = [
        r
        for r in SEPARATING_RULES
        if r.concept_key == "stromnetz-berlin:4.2" and r.status == "derived"
    ]
    when = r42.when.model_copy(update={"several_plants": None})
    rules = [r42.model_copy(update={"when": when})]
    site = yes_case()

    result = match(site, site.operator_id, rules=rules, concepts=SEPARATING_CATALOGUE)
    assert {d.field for c in result.conditional for d in c.depends_on} == {DELIMITATION}
    assert [q.field for q in asked_questions(site, result)] == [SEVERAL]


def _chain_asked(field: FactKey, asked: set[str]) -> bool:
    while field not in asked:
        if field not in PARENT:
            return False
        field = PARENT[field]
    return True


@pytest.mark.parametrize(
    "site",
    [
        yes_case(),
        yes_case(listed=True),
        yes_case(several_plants=True),
        production_facts(),
        production_facts(pv={"kwp": None, "feed_in": "surplus", "generation_metered": None,
                             "several_plants": True}),
    ],
    ids=["yes", "yes-listed", "several", "open-meter", "open-meter-several"],
)  # fmt: skip
def test_every_dependency_is_asked_or_waits_for_an_asked_question(site: SiteFacts) -> None:
    result = match(site, site.operator_id, rules=SEPARATING_RULES, concepts=SEPARATING_CATALOGUE)
    asked = {q.field for q in asked_questions(site, result)}

    assert result.conditional
    for concept in result.conditional:
        for dependency in concept.depends_on:
            assert _chain_asked(dependency.field, asked), (concept.number, dependency.field)


def test_an_open_generation_meter_is_asked_before_the_plant_count() -> None:
    site = production_facts()
    result = match(site, site.operator_id, rules=SEPARATING_RULES, concepts=SEPARATING_CATALOGUE)

    assert GENERATION in [q.field for q in asked_questions(site, result)]
    assert SEVERAL not in [q.field for q in asked_questions(site, result)]


class _NoSession:
    """A session that fails on any use: the route must not read the database."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"the database was read ({name})")


def test_site_questions_reads_no_database_without_a_gated_question() -> None:
    site = facts(pv=pv(generation_metered=None), unknown=[GENERATION])

    asked = site_questions(_NoSession(), site)  # type: ignore[arg-type]

    assert [q.field for q in asked] == [GENERATION]


def test_site_questions_reads_the_database_for_a_gated_question() -> None:
    with pytest.raises(AssertionError, match="the database was read"):
        site_questions(_NoSession(), yes_case())  # type: ignore[arg-type]
