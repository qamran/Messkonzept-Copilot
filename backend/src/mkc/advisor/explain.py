"""The explainer and its citation check (MKC-38, feature 55, design sections 7 and 9.5-9.6).

`recommend` turns the deterministic match (`mkc.advisor.match`) into a `Recommendation`: the
shown concepts with their matched LBS code (stated or inferred), an explanation, one citation
per shown concept (its approved record's document hash and PDF page) and the open questions
to clarify with the operator or the customer.

Decision 111: everything is built by code from the match, the records and the facts. No
model is called; `client` is accepted for a later ticket and not used. `check_citations`
checks a recommendation against the approved catalogue before the API returns it.
"""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from mkc.advisor.facts import FactKey, SiteFacts
from mkc.advisor.match import Concept, MatchResult, MatchStatus, RankedConcept, load_concepts, match
from mkc.advisor.questions import required_questions
from mkc.advisor.rules import Rule, load_rules
from mkc.models.client import ModelClient

Provenance = Literal["stated", "inferred"]
QuestionKind = Literal["ambiguous", "pending_review", "unknown_fact", "no_match", "out_of_scope"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class LbsMark(_Frozen):
    code: str
    provenance: Provenance


class RecommendedConcept(_Frozen):
    concept_id: int
    record_key: str
    number: str
    title: str
    lbs: list[LbsMark]


class RecordCitation(_Frozen):
    """An approved record and its PDF page. Not `Citation`: that is a rule's quote."""

    record_key: str
    concept_id: int
    number: str
    document: str
    """The record's `document_hash` column (`Concept.document`)."""
    page: int


class OpenQuestion(_Frozen):
    kind: QuestionKind
    text: str
    record_keys: list[str] = []
    field: FactKey | None = None


class Recommendation(_Frozen):
    operator_id: str
    status: MatchStatus
    concepts: list[RecommendedConcept]
    explanation: str
    citations: list[RecordCitation]
    questions: list[OpenQuestion]


class CitationError(ValueError):
    """A recommendation cites something that is not an approved record's page."""


def _shown(result: MatchResult) -> list[RankedConcept]:
    if result.status == "none":
        return []
    top = result.candidates[0].score
    return [c for c in result.candidates if c.score == top]


def _names(numbers: Sequence[str]) -> str:
    named = [f"Messkonzept {n}" for n in numbers]
    return named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]


def _lbs_phrase(ranked: RankedConcept) -> str:
    if ranked.lbs_provenance == "stated":
        return f"LBS code {ranked.lbs_code} (stated by the operator)"
    return f"LBS code {ranked.lbs_code} (inferred: the operator does not state it for this concept)"


def _questions(
    facts: SiteFacts,
    result: MatchResult,
    shown: list[RecommendedConcept],
    by_key: dict[str, Concept],
) -> list[OpenQuestion]:
    questions: list[OpenQuestion] = []
    if result.status == "ambiguous":
        questions.append(
            OpenQuestion(
                kind="ambiguous",
                text=f"Ask the operator which concept applies: {_names([c.number for c in shown])} "
                "fit the site equally well.",
                record_keys=[c.record_key for c in shown],
            )
        )
    if result.pending_review:
        numbers = [by_key[k].body.number if k in by_key else k for k in result.pending_review]
        questions.append(
            OpenQuestion(
                kind="pending_review",
                text=f"{_names(numbers)} would fit, but a rule of it waits for review; "
                "ask an admin to review it, or clarify the concept with the operator.",
                record_keys=list(result.pending_review),
            )
        )
    questions += [
        OpenQuestion(kind="unknown_fact", text=q.text, field=q.field)
        for q in required_questions(facts)
    ]
    questions += [OpenQuestion(kind="out_of_scope", text=n.message) for n in facts.out_of_scope]
    if result.status == "none" and not facts.out_of_scope and not result.pending_review:
        questions.append(
            OpenQuestion(
                kind="no_match",
                text="No approved concept fits these facts; "
                "clarify the metering with the operator.",
            )
        )
    return questions


def _explanation(facts: SiteFacts, result: MatchResult, shown: list[RankedConcept]) -> str:
    if facts.out_of_scope:
        return "The site is out of scope for the advisor, so no concept is recommended."
    if result.status == "none" and result.pending_review:
        text = (
            "No concept can be recommended yet: the concepts that would fit wait for a rule review."
        )
    elif result.status == "none":
        text = f"No approved concept of {facts.operator_id} fits the confirmed site facts."
    else:
        parts = [
            f"Messkonzept {c.number} ({c.title}, page {c.page}) with {_lbs_phrase(c)}"
            for c in shown
        ]
        if result.status == "match":
            text = f"{parts[0]} fits the confirmed site facts."
        else:
            text = (
                f"{len(shown)} concepts fit the confirmed site facts equally well: "
                + "; ".join(parts)
                + ". The operator has to say which one applies."
            )
    if required_questions(facts):
        text += " The result may change once the open questions are answered."
    return text


def recommend(
    facts: SiteFacts,
    *,
    rules: Sequence[Rule],
    concepts: Sequence[Concept],
    client: ModelClient | None = None,
) -> Recommendation:
    """The recommendation for confirmed facts (pure: no database, no model call).

    `client` is not used (decision 111): the explanation is a template over the match."""
    del client
    result = match(facts, facts.operator_id, rules=rules, concepts=concepts)
    ranked = _shown(result)
    by_id = {c.id: c for c in concepts}
    by_key = {c.record_key: c for c in concepts if c.body.operator == facts.operator_id}
    shown = [
        RecommendedConcept(
            concept_id=r.concept_id,
            record_key=by_id[r.concept_id].record_key,
            number=r.number,
            title=r.title,
            lbs=[LbsMark(code=r.lbs_code, provenance=r.lbs_provenance)],
        )
        for r in ranked
    ]
    citations = [
        RecordCitation(
            record_key=c.record_key,
            concept_id=c.concept_id,
            number=c.number,
            document=r.document,
            page=r.page,
        )
        for c, r in zip(shown, ranked, strict=True)
    ]
    return Recommendation(
        operator_id=facts.operator_id,
        status=result.status,
        concepts=shown,
        explanation=_explanation(facts, result, ranked),
        citations=citations,
        questions=_questions(facts, result, shown, by_key),
    )


def check_citations(rec: Recommendation, concepts: Sequence[Concept]) -> None:
    """Raise `CitationError` unless every citation is an approved record's own page of the
    recommendation's operator and every shown concept has one (`concepts`: the approved set)."""
    approved = {c.record_key: c for c in concepts}
    if rec.status == "none" and rec.concepts:
        raise CitationError("a result without a match shows a concept")
    for citation in rec.citations:
        record = approved.get(citation.record_key)
        if record is None:
            raise CitationError(f"{citation.record_key} is not an approved record")
        if record.body.operator != rec.operator_id:
            raise CitationError(f"{citation.record_key} is another operator's record")
        if (citation.concept_id, citation.number) != (record.id, record.body.number):
            raise CitationError(f"{citation.record_key}: the id or number is not the record's")
        if citation.document != record.document:
            raise CitationError(f"{citation.record_key}: the document is not the record's")
        if citation.page != record.body.source.page:
            raise CitationError(f"{citation.record_key}: page {citation.page} is not the record's")
    cited = {(c.record_key, c.concept_id) for c in rec.citations}
    for concept in rec.concepts:
        if (concept.record_key, concept.concept_id) not in cited:
            raise CitationError(f"{concept.record_key} is shown without a citation")


def recommend_site(
    session: Session, facts: SiteFacts, client: ModelClient | None = None
) -> Recommendation:
    """`recommend` over the stored rule table and the operator's approved catalogue, checked
    by `check_citations`; a `CitationError` propagates."""
    concepts = load_concepts(session, facts.operator_id)
    rec = recommend(facts, rules=load_rules(session), concepts=concepts, client=client)
    check_citations(rec, concepts)
    return rec
