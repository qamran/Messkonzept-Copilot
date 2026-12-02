"""MKC-38: gap tests from the test agent's mutation pass on `mkc.advisor.explain`.

Each test kills a mutant that survived the acceptance tests (named in its docstring).
"""

import re
from typing import Any

import pytest

from mkc.advisor.derive import derive_rules
from mkc.advisor.explain import CitationError, check_citations, recommend
from mkc.advisor.facts import SiteFacts
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import C2, C3, CATALOGUE, OPERATOR, OTHER_OPERATOR, RULES, facts, pv
from tests.advisor.test_explain import (
    APPROVED,
    HASH,
    METERED,
    SHARED_BATTERY,
    SURPLUS,
    prose_c4,
)
from tests.advisor.test_match_bound import prose

DERIVED = derive_rules(CATALOGUE, load_lbs())


def rec_for(site: SiteFacts, rules: Any = None, concepts: Any = None) -> Any:
    return recommend(
        site,
        rules=RULES if rules is None else rules,
        concepts=APPROVED if concepts is None else concepts,
    )


def test_lower_ranked_candidates_are_not_shown() -> None:
    """B2: only the candidates tied at the top are shown."""
    rec = rec_for(SURPLUS, rules=[*DERIVED, prose("machine_verified")])

    # match() ranks 2, 7, 8 here (test_match_bound.py); 2 alone is at the top.
    assert rec.status == "match"
    assert [c.number for c in rec.concepts] == ["2"]
    assert [c.number for c in rec.citations] == ["2"]


def test_the_pending_review_question_names_the_concept_by_number() -> None:
    """B3, B8: one waiting concept is named "Messkonzept <number>", not by its record key."""
    rec = rec_for(SHARED_BATTERY, rules=[*DERIVED, prose_c4("needs_review")])

    [pending] = [q for q in rec.questions if q.kind == "pending_review"]
    assert re.match(r"Messkonzept 4\b", pending.text)
    assert f"{OPERATOR}:4" not in pending.text


def test_an_out_of_scope_explanation_says_so() -> None:
    """B15."""
    site = SiteFacts.model_validate(
        {"operator_id": OPERATOR, "out_of_scope": [{"reason": "commercial", "message": "x"}]}
    )

    assert "out of scope" in rec_for(site).explanation.lower()


def test_a_concept_waiting_for_review_is_named_in_the_explanation() -> None:
    """B16."""
    rec = rec_for(SHARED_BATTERY, rules=[*DERIVED, prose_c4("needs_review")])

    assert "review" in rec.explanation.lower()


def test_a_single_match_is_not_explained_as_a_tie() -> None:
    """B18."""
    assert "equally" not in rec_for(METERED).explanation
    assert "equally" in rec_for(SURPLUS).explanation


def test_the_record_key_comes_from_the_record_not_the_bare_concept_key() -> None:
    """B23: the real catalogue stores the bare number (`3`) as `concept_key`."""
    bare = [c.model_copy(update={"concept_key": c.body.number}) for c in APPROVED]
    rec = rec_for(facts(pv=pv(generation_metered=True)), concepts=bare)

    assert [c.record_key for c in rec.concepts] == [f"{OPERATOR}:3"]
    assert [c.record_key for c in rec.citations] == [f"{OPERATOR}:3"]
    assert check_citations(rec, bare) is None


def test_an_extra_citation_to_another_operators_record_is_rejected() -> None:
    """B30: the valid citation stays, so only the operator check can catch the extra one."""
    rec = rec_for(facts())
    other = next(c for c in APPROVED if c.body.operator == OTHER_OPERATOR)
    extra = rec.citations[0].model_copy(
        update={
            "record_key": other.record_key,
            "concept_id": other.id,
            "page": other.body.source.page,
            "document": HASH,
        }
    )

    with pytest.raises(CitationError):
        check_citations(rec.model_copy(update={"citations": [*rec.citations, extra]}), APPROVED)


def test_a_concept_and_citation_with_another_records_id_are_rejected() -> None:
    """B31: concept and citation agree on the wrong id, so only the id check can catch it."""
    rec = rec_for(METERED)
    concept = rec.concepts[0].model_copy(update={"concept_id": C2.id})
    citation = rec.citations[0].model_copy(update={"concept_id": C2.id})

    with pytest.raises(CitationError):
        check_citations(
            rec.model_copy(update={"concepts": [concept], "citations": [citation]}), APPROVED
        )


def test_a_shown_concept_with_another_records_id_is_rejected() -> None:
    """B36: the citation is right, the shown concept names another record's id."""
    rec = rec_for(METERED)
    concept = rec.concepts[0].model_copy(update={"concept_id": C2.id})
    assert concept.record_key == C3.record_key

    with pytest.raises(CitationError):
        check_citations(rec.model_copy(update={"concepts": [concept]}), APPROVED)
