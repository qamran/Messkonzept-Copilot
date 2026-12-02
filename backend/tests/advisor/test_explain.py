"""MKC-38 (feature 55, design sections 7 and 9.5-9.6): the explainer and its citation check.

Pinned interface, `mkc.advisor.explain` (the development agent builds it):

- `LbsMark(code: str, provenance: "stated" | "inferred")`.
- `RecommendedConcept(concept_id: int, record_key: str, number: str, title: str,
  lbs: list[LbsMark])`: `record_key` is `Concept.record_key` (`<operator>:<number>`).
- `RecordCitation(record_key: str, concept_id: int, number: str, document: str, page: int)`:
  `document` is the record's document hash (`Concept.document`, the `document_hash` column,
  never the body's `source.document`), `page` the record's `body.source.page`. Named
  `RecordCitation` because `mkc.advisor.rules.Citation` (a rule's quote) already exists.
- `OpenQuestion(kind, text: str, record_keys: list[str] = [], field: FactKey | None = None)`,
  `kind` one of `"ambiguous"`, `"pending_review"`, `"unknown_fact"`, `"no_match"`,
  `"out_of_scope"`: a question to clarify with the operator (or the customer).
- `Recommendation(operator_id: str, status: "match" | "ambiguous" | "none",
  concepts: list[RecommendedConcept], explanation: str, citations: list[RecordCitation],
  questions: list[OpenQuestion])`.
- `recommend(facts, *, rules, concepts, client: ModelClient | None = None) -> Recommendation`:
  pure, like `match` (the operator is `facts.operator_id`). `concepts` are the shown
  candidates: the one top candidate for `match`, every candidate tied at the top for
  `ambiguous`, none for `none`, in rank order; each with the matched LBS code and its
  provenance. `citations` hold exactly one citation per shown concept (its record's page),
  nothing else. `questions`: one `ambiguous` question naming the tied concepts; one
  `pending_review` question naming the concepts held back by a rule review
  (`MatchResult.pending_review`); one `unknown_fact` question per
  `mkc.advisor.questions.required_questions(facts)` entry (same `field` and `text`); one
  `out_of_scope` question per scope note (its `message`); a `no_match` question when the
  status is `none`, the site is in scope and no concept waits for review.
- `recommend_site(session, facts, client=None)`: `recommend` over `load_rules` and
  `load_concepts(session, facts.operator_id)` (tested through the route).
- `CitationError(ValueError)`; `check_citations(rec, concepts) -> None`: raises
  `CitationError` when a citation names a record that is not among `concepts` (the approved
  catalogue) or is another operator's, when its document or page is not that record's, when
  a shown concept has no citation, or when a `none` result shows a concept. The ticket's
  `check_citations(rec)` needs the approved set to check against, so it is passed in.
- The explanation, the LBS marks, the citations and the questions are built by code from the
  match result. A model may phrase a summary (role `explain`, `ModelClient.chat` only, no
  tools; record and site data only in user messages, wrapped as data), but a model reply can
  never mark an inferred code as stated, and a model error never loses the recommendation.

Fixtures: the synthetic `musterstadt-netz` catalogue and rules of `scenarios.py`; every
record's `document_hash` column is `HASH`, while its body's `source.document` is another
value, as in the real catalogue.
"""

import importlib
import re
from types import ModuleType
from typing import Any

import pytest

from mkc.advisor.derive import derive_rules
from mkc.advisor.facts import SiteFacts
from mkc.advisor.questions import required_questions
from mkc.advisor.rules import Rule
from mkc.models.client import CallTrace, ModelClient
from mkc.models.types import TransientModelError
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import (
    C2,
    C3,
    C4,
    CATALOGUE,
    DEV_SCENARIOS,
    ERZEUGUNG_GEMESSEN,
    ERZEUGUNG_UNGEMESSEN,
    OPERATOR,
    OTHER_OPERATOR,
    RULES,
    facts,
    pv,
    rule,
)
from tests.models.fakes import FakeChatModel, ai, fake
from tests.models.test_client import Built, config

HASH = "e" * 64
"""The records' `document_hash` column; the bodies' `source.document` is `"d" * 64`."""

APPROVED = [c.model_copy(update={"document_hash": HASH}) for c in CATALOGUE]
OURS = [c for c in APPROVED if c.body.operator == OPERATOR]

METERED = facts(pv=pv(generation_metered=True))
"""`pv-generation-metered`: C3 alone, whose only LBS code is inferred."""
SURPLUS = facts(pv=pv())
"""`pv-surplus-two-equal-concepts`: C2 (stated) and C8 (inferred) tie: ambiguous."""
SHARED_BATTERY = facts(pv=pv(), battery={"present": True, "inverter": "shared"})
"""`pv-battery-shared-inverter`: C4 alone, stated."""


def explain() -> ModuleType:
    """Imported per test, so a missing module fails each test, not the collection."""
    return importlib.import_module("mkc.advisor.explain")


def recommend(site: SiteFacts, rules: list[Rule] | None = None, **kwargs: Any) -> Any:
    return explain().recommend(
        site, rules=RULES if rules is None else rules, concepts=APPROVED, **kwargs
    )


def model_client(text: str) -> tuple[ModelClient, FakeChatModel, list[CallTrace]]:
    model = fake(ai(text))
    traces: list[CallTrace] = []
    return ModelClient(config(), Built(model), tracers=[traces.append]), model, traces


def numbers(rec: Any) -> list[str]:
    return [c.number for c in rec.concepts]


def kinds(rec: Any) -> list[str]:
    return [q.kind for q in rec.questions]


def prose_c4(status: str) -> Rule:
    """C4's drafted prose row (as in `test_match_bound.py`): the battery on the PV inverter."""
    drafted = rule("c4-prose", {"battery_inverter": "shared"}, [c.code for c in C4.body.lbs])
    raw: dict[str, Any] = drafted.model_dump() | {"concept_key": C4.concept_key}
    raw["status"] = status
    raw["provenance"] |= {
        "drafted_by": "openrouter:a/cheap",
        "citation": {"document": HASH, "page": 6, "quote": "gemeinsamer Wechselrichter"},
    }
    return Rule.model_validate(raw)


# --- the ticket's named tests ---------------------------------------------------------------


def test_citation_to_unapproved_record_rejected() -> None:
    rec = recommend(METERED)
    assert rec.status == "match"
    cited = rec.citations[0]
    unknown = cited.model_copy(update={"record_key": f"{OPERATOR}:99", "number": "99"})

    with pytest.raises(explain().CitationError):
        explain().check_citations(rec.model_copy(update={"citations": [unknown]}), APPROVED)


def test_ambiguous_result_lists_questions_for_operator() -> None:
    rec = recommend(SURPLUS)

    assert rec.status == "ambiguous"
    assert numbers(rec) == ["2", "8"]
    asked = [q for q in rec.questions if q.kind == "ambiguous"]
    assert len(asked) == 1
    assert asked[0].record_keys == [f"{OPERATOR}:2", f"{OPERATOR}:8"]
    assert re.search(r"\b2\b", asked[0].text) and re.search(r"\b8\b", asked[0].text)
    assert "no_match" not in kinds(rec)


def test_explanation_mentions_inferred_lbs_as_inferred() -> None:
    rec = recommend(METERED)

    assert numbers(rec) == ["3"]
    assert [(m.code, m.provenance) for m in rec.concepts[0].lbs] == [
        (ERZEUGUNG_GEMESSEN, "inferred")
    ]
    assert ERZEUGUNG_GEMESSEN in rec.explanation
    assert "inferred" in rec.explanation.lower()


# --- the recommendation -----------------------------------------------------------------------


def test_a_match_shows_one_concept_with_its_stated_lbs() -> None:
    rec = recommend(SHARED_BATTERY)

    assert rec.operator_id == OPERATOR
    assert rec.status == "match"
    [shown] = rec.concepts
    assert (shown.concept_id, shown.record_key, shown.number, shown.title) == (
        C4.id,
        C4.record_key,
        "4",
        C4.body.title,
    )
    assert [(m.code, m.provenance) for m in shown.lbs] == [(ERZEUGUNG_UNGEMESSEN, "stated")]
    assert "4" in rec.explanation and C4.body.title in rec.explanation
    assert "inferred" not in rec.explanation.lower()
    assert rec.questions == []


def test_each_shown_concept_has_one_citation_of_its_record_page() -> None:
    rec = recommend(SURPLUS)

    expected = [
        (f"{OPERATOR}:{n}", c.id, n, HASH, c.body.source.page)
        for n, c in (("2", C2), ("8", next(x for x in OURS if x.body.number == "8")))
    ]
    assert [
        (c.record_key, c.concept_id, c.number, c.document, c.page) for c in rec.citations
    ] == expected


def test_citations_name_the_document_hash_column_not_the_body() -> None:
    rec = recommend(METERED)

    assert [c.document for c in rec.citations] == [HASH]
    assert C3.body.source.document != HASH


def test_an_inferred_lbs_is_never_marked_stated_in_an_ambiguous_result() -> None:
    rec = recommend(SURPLUS)

    marks = {c.number: [(m.code, m.provenance) for m in c.lbs] for c in rec.concepts}
    assert marks == {
        "2": [(ERZEUGUNG_UNGEMESSEN, "stated")],
        "8": [(ERZEUGUNG_UNGEMESSEN, "inferred")],
    }
    assert "inferred" in rec.explanation.lower()


def test_no_match_shows_no_concept_and_no_citation() -> None:
    separate = facts(pv=pv(), battery={"present": True, "inverter": "separate"})
    rec = recommend(separate)

    assert rec.status == "none"
    assert rec.concepts == [] and rec.citations == []
    assert kinds(rec) == ["no_match"]
    assert rec.questions[0].text.strip()
    assert rec.explanation.strip()


def test_a_needed_unknown_fact_becomes_an_open_question() -> None:
    site = facts(pv=pv(generation_metered=None), unknown=["pv.generation_metered"])
    rec = recommend(site)

    asked = [(q.field, q.text) for q in rec.questions if q.kind == "unknown_fact"]
    assert asked == [(q.field, q.text) for q in required_questions(site)]
    assert asked != []


def test_a_concept_waiting_for_rule_review_becomes_an_open_question() -> None:
    derived = derive_rules(CATALOGUE, load_lbs())
    rec = recommend(SHARED_BATTERY, rules=[*derived, prose_c4("needs_review")])

    assert rec.status == "none"
    assert rec.concepts == [] and rec.citations == []
    pending = [q for q in rec.questions if q.kind == "pending_review"]
    assert [q.record_keys for q in pending] == [[C4.concept_key]]
    assert "no_match" not in kinds(rec)


def test_an_out_of_scope_site_lists_its_notes() -> None:
    message = "Commercial sites are not covered; clarify with the operator."
    site = SiteFacts.model_validate(
        {"operator_id": OPERATOR, "out_of_scope": [{"reason": "commercial", "message": message}]}
    )
    rec = recommend(site)

    assert rec.status == "none" and rec.concepts == []
    assert [(q.kind, q.text) for q in rec.questions] == [("out_of_scope", message)]


def test_another_operators_records_are_never_shown() -> None:
    site = facts()  # household without PV: C1 and andere-netz's C1 both fit the rule
    rec = recommend(site)

    assert [c.record_key for c in rec.concepts] == [f"{OPERATOR}:1"]
    assert all(c.record_key.startswith(f"{OPERATOR}:") for c in rec.citations)


@pytest.mark.parametrize(("name", "site", "status", "expected"), DEV_SCENARIOS)
def test_every_dev_scenario_passes_the_citation_check(
    name: str, site: SiteFacts, status: str, expected: list[str]
) -> None:
    rec = recommend(site)

    assert (rec.status, numbers(rec)) == (status, expected)
    assert explain().check_citations(rec, APPROVED) is None


def test_same_input_same_recommendation() -> None:
    assert recommend(SURPLUS) == recommend(SURPLUS)


# --- check_citations ------------------------------------------------------------------------


def _with(rec: Any, **changes: Any) -> Any:
    return rec.model_copy(update={"citations": [rec.citations[0].model_copy(update=changes)]})


def test_a_valid_recommendation_passes_the_check() -> None:
    rec = recommend(METERED)

    assert explain().check_citations(rec, APPROVED) is None


def test_a_citation_to_another_operators_record_is_rejected() -> None:
    other = next(c for c in APPROVED if c.body.operator == OTHER_OPERATOR)
    rec = _with(
        recommend(facts()),
        record_key=other.record_key,
        concept_id=other.id,
        page=other.body.source.page,
    )

    with pytest.raises(explain().CitationError):
        explain().check_citations(rec, APPROVED)


def test_a_citation_to_a_page_that_is_not_the_records_is_rejected() -> None:
    rec = recommend(METERED)

    with pytest.raises(explain().CitationError):
        explain().check_citations(_with(rec, page=rec.citations[0].page + 1), APPROVED)


def test_a_citation_with_another_records_id_is_rejected() -> None:
    rec = recommend(METERED)

    with pytest.raises(explain().CitationError):
        explain().check_citations(_with(rec, concept_id=C2.id), APPROVED)


def test_a_citation_to_the_bodys_document_is_rejected() -> None:
    rec = recommend(METERED)

    with pytest.raises(explain().CitationError):
        explain().check_citations(_with(rec, document=C3.body.source.document), APPROVED)


def test_a_record_missing_from_the_approved_set_is_rejected() -> None:
    rec = recommend(METERED)
    without_c3 = [c for c in APPROVED if c.id != C3.id]

    with pytest.raises(explain().CitationError):
        explain().check_citations(rec, without_c3)


def test_a_concept_without_a_citation_is_rejected() -> None:
    rec = recommend(METERED).model_copy(update={"citations": []})

    with pytest.raises(explain().CitationError):
        explain().check_citations(rec, APPROVED)


def test_a_concept_in_a_none_result_is_rejected() -> None:
    rec = recommend(METERED).model_copy(update={"status": "none"})

    with pytest.raises(explain().CitationError):
        explain().check_citations(rec, APPROVED)


def test_citation_error_is_a_value_error() -> None:
    assert issubclass(explain().CitationError, ValueError)


# --- a model, if the explainer uses one ---------------------------------------------------


def test_a_model_reply_never_marks_an_inferred_code_stated() -> None:
    claim = f"The operator states LBS {ERZEUGUNG_GEMESSEN} for this concept."
    client, _model, _traces = model_client(claim)

    rec = recommend(METERED, client=client)

    assert claim not in rec.explanation
    assert [(m.code, m.provenance) for m in rec.concepts[0].lbs] == [
        (ERZEUGUNG_GEMESSEN, "inferred")
    ]
    assert "inferred" in rec.explanation.lower()
    assert explain().check_citations(rec, APPROVED) is None


def test_model_calls_use_the_explain_role_chat_and_no_tools() -> None:
    client, model, traces = model_client("A short summary.")

    recommend(SURPLUS, client=client)

    assert all((t.role, t.method) == ("explain", "chat") for t in traces)
    assert model.bound_tools == []
    for messages in model.seen:
        system = " ".join(str(m.content) for m in messages if m.type == "system")
        assert C2.body.title not in system


def test_a_model_error_never_loses_the_recommendation() -> None:
    model = fake(error=TransientModelError("provider down"))
    client = ModelClient(config(), Built(model))

    rec = recommend(METERED, client=client)

    assert numbers(rec) == ["3"]
    assert rec.explanation.strip()
    assert explain().check_citations(rec, APPROVED) is None
