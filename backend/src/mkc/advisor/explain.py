"""The explainer and its citation check (MKC-38, feature 55, design sections 7 and 9.5-9.6).

`recommend` turns the deterministic match (`mkc.advisor.match`) into a `Recommendation`: the
shown concepts with their matched LBS code (stated or inferred), an explanation, one citation
per shown concept (its approved record's document hash and PDF page) and the open questions
to clarify with the operator or the customer.

Decision 111: everything is built by code from the match, the records and the facts. No
model is called; `client` is accepted for a later ticket and not used. `check_citations`
checks a recommendation against the approved catalogue before the API returns it.

MKC-315 (decision 112): concepts that fit only depending on an open fact
(`MatchResult.conditional`) are shown apart, in `conditional`, each with its citation and
the answers it needs; never in `concepts`. The status is `conditional` when no concept fits
on the known facts but at least one fits conditionally; `none` only when nothing fits even
conditionally. Beside a confirmed match the explanation names the confirmed concept as the
recommendation and lists the conditional ones as depending on the answers. Each
`unknown_fact` question says which conditional concepts each answer leads to (`answers`).

MKC-317 (decision 121): the open questions are `asked_questions`, so the plant count and
the delimitation are asked only when a conditional concept depends on them.

MKC-365.2 (decision 329): a shown concept carries every code the matched rows list
(`RankedConcept.lbs`), each with its provenance and the condition the record holds for it
(printed by the operator for a stated code; for an inferred code, from the extraction's
`infer_lbs`, approved by a reviewer). With two or more codes the text names each with its
condition and says, by provenance, which codes the operator prints and which are inferred,
not printed; the condition decides and the advisor picks none. Only when every code is
stated does it say "the operator prints N codes". A one-code concept reads as before.
"""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from mkc.advisor.facts import FactKey, SiteFacts
from mkc.advisor.match import (
    Concept,
    ConditionalConcept,
    Dependency,
    MatchResult,
    RankedConcept,
    asked_questions,
    load_concepts,
    match,
)
from mkc.advisor.questions import QUESTIONS
from mkc.advisor.rules import Rule, load_rules
from mkc.extraction.sources import source_links
from mkc.models.client import ModelClient
from mkc.rag.passages import LegalReasons  # MKC-51

Provenance = Literal["stated", "inferred"]
QuestionKind = Literal["ambiguous", "pending_review", "unknown_fact", "no_match", "out_of_scope"]
RecommendationStatus = Literal["match", "ambiguous", "conditional", "none"]

FACT_NAMES: dict[FactKey, str] = {
    "pv.kwp": "PV size",
    "pv.feed_in": "PV feed-in",
    "pv.generation_metered": "own generation meter",
    "pv.several_plants": "several generation plants",
    "pv.delimitation": "delimitation measurement",
    "battery.present": "battery",
    "battery.inverter": "battery inverter",
    "sve.modul14a": "§14a module",
    "extra_households": "further households",
}
"""How a dependency names its fact (the frontend card uses the same names)."""

HOUSEHOLD_ANSWERS = ["0", "1 or more"]
"""The households question has no options; its dependencies use these answers."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class LbsMark(_Frozen):
    code: str
    provenance: Provenance
    condition: str | None = None
    """The record's condition for the code (decision 329): printed by the operator for a
    stated code, written at extraction (`infer_lbs`) for an inferred one; None if none."""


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
    source_url: str | None = None
    """MKC-595: where the operator publishes the document (the exact edition, else the
    allow-list's URL; `mkc.extraction.sources`), set by `recommend_site`; else null."""


class ConditionalRecommendation(RecommendedConcept):
    """MKC-315: a concept that fits only if the open facts get these answers."""

    depends_on: list[Dependency]


class AnswerOutcome(_Frozen):
    """MKC-315: the conditional concepts an answer to an open question leads to."""

    answer: str
    record_keys: list[str]


class OpenQuestion(_Frozen):
    kind: QuestionKind
    text: str
    record_keys: list[str] = []
    field: FactKey | None = None
    answers: list[AnswerOutcome] = []


class Recommendation(_Frozen):
    operator_id: str
    status: RecommendationStatus
    concepts: list[RecommendedConcept]
    explanation: str
    citations: list[RecordCitation]
    questions: list[OpenQuestion]
    conditional: list[ConditionalRecommendation] = []
    legal_reasons: LegalReasons | None = None  # MKC-51: set by the recommend route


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


def condition_text(depends_on: Sequence[Dependency]) -> str:
    """`if own generation meter is no and further households is 0`."""
    return "if " + " and ".join(f"{FACT_NAMES[d.field]} is {d.value}" for d in depends_on)


def _options(field: FactKey) -> list[str]:
    options = next(opts for key, _text, opts, _asked in QUESTIONS if key == field)
    return options or HOUSEHOLD_ANSWERS


def _answers(field: FactKey, conditional: list[ConditionalRecommendation]) -> list[AnswerOutcome]:
    outcomes = []
    for option in _options(field):
        keys = [
            c.record_key
            for c in conditional
            if any(d.field == field and d.value == option for d in c.depends_on)
        ]
        if keys:
            outcomes.append(AnswerOutcome(answer=option, record_keys=keys))
    return outcomes


def _code_phrase(code: str, provenance: Provenance) -> str:
    if provenance == "stated":
        return f"LBS code {code} (stated by the operator)"
    return f"LBS code {code} (inferred: the operator does not state it for this concept)"


def _codes(codes: Sequence[str]) -> str:
    """`LBS code X` or `LBS codes X and Y`."""
    if len(codes) == 1:
        return f"LBS code {codes[0]}"
    return "LBS codes " + ", ".join(codes[:-1]) + " and " + codes[-1]


def _who_prints(ranked: RankedConcept) -> str:
    """The closing clause by provenance: an inferred code is never said to be printed."""
    printed = [o.code for o in ranked.lbs if o.provenance == "stated"]
    inferred = [o.code for o in ranked.lbs if o.provenance == "inferred"]
    if not inferred:
        return (
            f"the operator prints {len(printed)} codes for this concept and the condition decides"
        )
    if not printed:
        # Only the shown codes: the record may state another one no matched row lists.
        if len(inferred) == 2:
            which = "neither of these codes; both are"
        else:
            which = f"none of these {len(inferred)} codes; all are"
        return f"the operator prints {which} inferred, not printed, and the condition decides"
    verb = "is" if len(inferred) == 1 else "are"
    return (
        f"the operator prints {_codes(printed)} for this concept; {_codes(inferred)} {verb}"
        " inferred, not printed; the condition decides"
    )


def _lbs_phrase(ranked: RankedConcept) -> str:
    """One code as before; two or more each with its condition, and the advisor picks none."""
    if len(ranked.lbs) < 2:
        return _code_phrase(ranked.lbs_code, ranked.lbs_provenance)
    named = [
        _code_phrase(o.code, o.provenance) + (f" where '{o.condition}'" if o.condition else "")
        for o in ranked.lbs
    ]
    return ", or ".join(named) + f" ({_who_prints(ranked)}; the advisor picks none)"


def _questions(
    facts: SiteFacts,
    result: MatchResult,
    shown: list[RecommendedConcept],
    by_key: dict[str, Concept],
    conditional: list[ConditionalRecommendation],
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
        OpenQuestion(
            kind="unknown_fact",
            text=q.text,
            field=q.field,
            answers=_answers(q.field, conditional),
        )
        for q in asked_questions(facts, result)
    ]
    questions += [OpenQuestion(kind="out_of_scope", text=n.message) for n in facts.out_of_scope]
    if (
        result.status == "none"
        and not result.conditional
        and not facts.out_of_scope
        and not result.pending_review
    ):
        questions.append(
            OpenQuestion(
                kind="no_match",
                text="No approved concept fits these facts; "
                "clarify the metering with the operator.",
            )
        )
    return questions


def _conditional_text(result: MatchResult) -> str:
    parts = [
        f"Messkonzept {c.number} ({c.title}, page {c.page}) with {_lbs_phrase(c)}, "
        + condition_text(c.depends_on)
        for c in result.conditional
    ]
    return "; ".join(parts) + "."


def _explanation(facts: SiteFacts, result: MatchResult, shown: list[RankedConcept]) -> str:
    if facts.out_of_scope:
        return "The site is out of scope for the advisor, so no concept is recommended."
    if result.status == "none" and result.conditional:
        text = (
            f"No approved concept of {facts.operator_id} can be confirmed on the known facts "
            "yet. These concepts depend on your answers to the open questions: "
            + _conditional_text(result)
        )
        if result.pending_review:
            text += " Other concepts that would fit wait for a rule review."
        return text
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
    if result.conditional:
        text += " These concepts depend on your answers instead: " + _conditional_text(result)
    if asked_questions(facts, result):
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
    shown = [_shown_concept(r, by_id) for r in ranked]
    conditional = [
        ConditionalRecommendation(**_shown_concept(c, by_id).model_dump(), depends_on=c.depends_on)
        for c in result.conditional
    ]
    citations = [
        RecordCitation(
            record_key=c.record_key,
            concept_id=c.concept_id,
            number=c.number,
            document=r.document,
            page=r.page,
        )
        for c, r in zip([*shown, *conditional], [*ranked, *result.conditional], strict=True)
    ]
    status: RecommendationStatus = result.status
    if result.status == "none" and result.conditional:
        status = "conditional"
    return Recommendation(
        operator_id=facts.operator_id,
        status=status,
        concepts=shown,
        explanation=_explanation(facts, result, ranked),
        citations=citations,
        questions=_questions(facts, result, shown, by_key, conditional),
        conditional=conditional,
    )


def _shown_concept(
    ranked: RankedConcept | ConditionalConcept, by_id: dict[int, Concept]
) -> RecommendedConcept:
    return RecommendedConcept(
        concept_id=ranked.concept_id,
        record_key=by_id[ranked.concept_id].record_key,
        number=ranked.number,
        title=ranked.title,
        lbs=[
            LbsMark(code=o.code, provenance=o.provenance, condition=o.condition) for o in ranked.lbs
        ]
        or [LbsMark(code=ranked.lbs_code, provenance=ranked.lbs_provenance)],
    )


def check_citations(rec: Recommendation, concepts: Sequence[Concept]) -> None:
    """Raise `CitationError` unless every citation is an approved record's own page of the
    recommendation's operator and every shown concept has one (`concepts`: the approved set)."""
    approved = {c.record_key: c for c in concepts}
    if rec.status in ("none", "conditional") and rec.concepts:
        raise CitationError("a result without a match shows a confirmed concept")
    if rec.status == "none" and rec.conditional:
        raise CitationError("a result without a match shows a conditional concept")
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
    for concept in [*rec.concepts, *rec.conditional]:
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
    links = source_links(session, {c.document for c in rec.citations})  # MKC-595
    linked = [
        c.model_copy(update={"source_url": links.url(c.document, rec.operator_id)})
        for c in rec.citations
    ]
    return rec.model_copy(update={"citations": linked})
