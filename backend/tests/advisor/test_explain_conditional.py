"""MKC-315: the recommendation shows conditional candidates, never as the confirmed answer.

Pinned interface, `mkc.advisor.explain` (on top of MKC-38's, see `test_explain.py`):

- `Recommendation.status` gains `"conditional"`: no concept fits on the known facts, but at
  least one fits depending on an open fact (`MatchResult.conditional`, see
  `test_match_conditional.py`). `"none"` now means nothing fits even conditionally. `match`
  and `ambiguous` keep their meaning; `MatchResult.status` itself does not change.
- `Recommendation.conditional: list[ConditionalRecommendation] = []`, in the matcher's
  order; `ConditionalRecommendation(RecommendedConcept)` adds
  `depends_on: list[Dependency]` (`mkc.advisor.match.Dependency`). `concepts` keeps only
  the confirmed concepts (empty in a `conditional` result).
- `citations`: exactly one per concept in `concepts` and one per concept in `conditional`
  (its record's page), confirmed ones first, nothing else.
- `OpenQuestion.answers: list[AnswerOutcome] = []`, `AnswerOutcome(answer: str,
  record_keys: list[str])`: on an `unknown_fact` question, which conditional concepts each
  answer leads to (only answers that lead to one, in the question's option order; for
  `extra_households` `"0"` before `"1 or more"`; record keys in the conditional order). The
  question's `text` and `field` stay `required_questions`'s.
- No `no_match` question in a `conditional` result; no `ambiguous` question for conditional
  concepts. The explanation names each conditional concept and says it depends on the
  answers; it never says a conditional concept fits the confirmed facts.
- `check_citations` also raises when a conditional concept has no citation, and when a
  `none` or `conditional` result shows a confirmed concept, or a `none` result a conditional
  one.

Fixtures: `conditional_fixtures.py` (the production case) and `scenarios.py`.
"""

import importlib
import re
from types import ModuleType
from typing import Any

import pytest

from mkc.advisor.questions import required_questions
from tests.advisor.conditional_fixtures import (
    B22,
    B33,
    BERLIN,
    BERLIN_CATALOGUE,
    BERLIN_HASH,
    BERLIN_RULES,
    answered,
    production_facts,
)
from tests.advisor.scenarios import CATALOGUE, OPERATOR, RULES, facts, pv

GENERATION = "pv.generation_metered"
KEY_22 = f"{BERLIN}:2.2"
KEY_33 = f"{BERLIN}:3.3"


def explain() -> ModuleType:
    """Imported per test, as in `test_explain.py`."""
    return importlib.import_module("mkc.advisor.explain")


def berlin(site: Any) -> Any:
    return explain().recommend(site, rules=BERLIN_RULES, concepts=BERLIN_CATALOGUE)


def ours(site: Any) -> Any:
    return explain().recommend(site, rules=RULES, concepts=CATALOGUE)


def numbers(items: Any) -> list[str]:
    return [c.number for c in items]


def kinds(rec: Any) -> list[str]:
    return [q.kind for q in rec.questions]


def answers(question: Any) -> list[tuple[str, list[str]]]:
    return [(a.answer, list(a.record_keys)) for a in question.answers]


def asked(rec: Any, field: str) -> Any:
    [question] = [q for q in rec.questions if q.kind == "unknown_fact" and q.field == field]
    return question


# --- the production case ---------------------------------------------------------------------


def test_the_production_case_shows_conditional_candidates_not_no_match() -> None:
    rec = berlin(production_facts())

    assert rec.status == "conditional"
    assert rec.concepts == []
    # MKC-317: 3.3 also needs one plant, scores 7 to 2.2's 6 and comes first.
    assert numbers(rec.conditional) == ["3.3", "2.2"]
    assert [[(d.field, d.value) for d in c.depends_on] for c in rec.conditional] == [
        [(GENERATION, "yes"), ("pv.several_plants", "no")],
        [(GENERATION, "no")],
    ]
    assert "no_match" not in kinds(rec)
    assert "ambiguous" not in kinds(rec)


def test_each_conditional_candidate_has_exactly_one_citation_of_its_page() -> None:
    rec = berlin(production_facts())

    assert [(c.record_key, c.concept_id, c.number, c.document, c.page) for c in rec.citations] == [
        (KEY_33, B33.id, "3.3", BERLIN_HASH, B33.body.source.page),  # MKC-317: rank order
        (KEY_22, B22.id, "2.2", BERLIN_HASH, B22.body.source.page),
    ]
    assert explain().check_citations(rec, BERLIN_CATALOGUE) is None


def test_a_conditional_candidate_keeps_its_lbs_provenance() -> None:
    rec = berlin(production_facts())

    for item, record in zip(rec.conditional, (B33, B22), strict=True):  # MKC-317: rank order
        assert (item.record_key, item.concept_id, item.title) == (
            record.record_key,
            record.id,
            record.body.title,
        )
        assert [(m.code, m.provenance) for m in item.lbs] == [(record.body.lbs[0].code, "stated")]


def test_each_open_question_names_the_concept_each_answer_leads_to() -> None:
    site = production_facts()
    rec = berlin(site)

    meter = asked(rec, GENERATION)
    assert answers(meter) == [("yes", [KEY_33]), ("no", [KEY_22])]
    households = asked(rec, "extra_households")
    assert answers(households) == []  # no row depends on it
    unknown = [(q.field, q.text) for q in rec.questions if q.kind == "unknown_fact"]
    assert unknown == [(q.field, q.text) for q in required_questions(site)]


def test_the_explanation_never_presents_a_conditional_candidate_as_confirmed() -> None:
    rec = berlin(production_facts())
    text = rec.explanation

    assert re.search(r"\b2\.2\b", text) and re.search(r"\b3\.3\b", text)
    assert "depend" in text.lower()
    assert "fits the confirmed site facts" not in text
    assert f"No approved concept of {BERLIN} fits" not in text


def test_answering_both_questions_gives_one_match() -> None:
    rec = berlin(answered(generation_metered=False, extra_households=0))

    assert rec.status == "match"
    assert numbers(rec.concepts) == ["2.2"]
    assert rec.conditional == []
    assert [c.record_key for c in rec.citations] == [KEY_22]
    assert rec.questions == []
    assert explain().check_citations(rec, BERLIN_CATALOGUE) is None


# --- the synthetic catalogue ----------------------------------------------------------------


def test_a_full_match_shows_no_conditional_candidate() -> None:
    rec = ours(facts(pv=pv(), battery={"present": True, "inverter": "shared"}))

    assert (rec.status, numbers(rec.concepts), rec.conditional) == ("match", ["4"], [])


def test_no_match_only_when_nothing_fits_even_conditionally() -> None:
    rec = ours(facts(pv=pv(), battery={"present": True, "inverter": "separate"}))

    assert (rec.status, rec.concepts, rec.conditional, rec.citations) == ("none", [], [], [])
    assert kinds(rec) == ["no_match"]


def test_an_unknown_battery_question_names_both_branches() -> None:
    rec = ours(facts(pv=pv(), unknown=["battery.present"]))

    assert rec.status == "conditional"
    assert numbers(rec.conditional) == ["4", "2", "8"]
    assert answers(asked(rec, "battery.present")) == [
        ("yes", [f"{OPERATOR}:4"]),
        ("no", [f"{OPERATOR}:2", f"{OPERATOR}:8"]),
    ]
    assert len(rec.citations) == 3
    assert explain().check_citations(rec, CATALOGUE) is None


def test_an_inferred_code_stays_inferred_in_a_conditional_candidate() -> None:
    rec = ours(facts(pv=pv(generation_metered=None), unknown=[GENERATION]))

    marks = {c.number: [m.provenance for m in c.lbs] for c in rec.conditional}
    assert marks == {"2": ["stated"], "8": ["inferred"], "3": ["inferred"]}


# --- check_citations ------------------------------------------------------------------------


def test_a_conditional_candidate_without_a_citation_is_rejected() -> None:
    rec = berlin(production_facts())
    without = rec.model_copy(update={"citations": rec.citations[:1]})

    with pytest.raises(explain().CitationError):
        explain().check_citations(without, BERLIN_CATALOGUE)


def test_a_conditional_result_never_shows_a_confirmed_concept() -> None:
    rec = berlin(production_facts())
    confirmed = rec.model_copy(update={"concepts": [rec.conditional[0]]})

    with pytest.raises(explain().CitationError):
        explain().check_citations(confirmed, BERLIN_CATALOGUE)


def test_a_none_result_never_shows_a_conditional_concept() -> None:
    rec = berlin(production_facts())
    none = rec.model_copy(update={"status": "none"})

    with pytest.raises(explain().CitationError):
        explain().check_citations(none, BERLIN_CATALOGUE)
