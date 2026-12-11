"""Deterministic matching (MKC-37, feature 54, decision 108): confirmed site facts map to LBS
codes and to the operator's approved concepts, through the rule table. No model is called.

- A rule holds when every condition of its `when` holds for the facts. Presence conditions
  (`pv`, `battery`, `sve`) read a missing object as absent (`battery` also `present: false`),
  except that a battery listed unknown (`battery.present`) satisfies neither value. A value
  condition never holds for a value that is unknown (`None`).
- A concept meets a rule when one of its LBS codes is in the rule's `lbs` and its drawing
  meets the rule's `concept` needs.
- Only usable rows count (`USABLE_STATUSES`); a `needs_review` row never does.
- General rows (no `concept_key`) apply to every concept they fit; a concept's score is the
  largest number of conditions among the general rows it meets.
- Bound rows (coordinator ruling A, 01.12.2026): a concept with rows of its own (its derived
  row and drafted prose rows) is decided by them alone. Its effective conditions are all of
  its usable rows' conditions together; its score is how many distinct conditions that is.
  A concept with an own `needs_review` row is not a candidate: when its usable rows hold, it
  is named in `pending_review` instead, so the advisor can say it awaits rule review.
- Candidates are ordered by score (high first), then concept number (natural order), then
  id. One top candidate is `match`, several tied at the top `ambiguous`, none `none`.

MKC-315 (decision 112): conditional concepts. An **open fact** is one the advisor asks: a
field of `required_questions(facts)`, plus `battery.inverter` while `battery.present` is
open. A condition on an open fact that does not already hold becomes a `Dependency` (the
answer it needs, in the question's option vocabulary); every other condition must hold as
before. A concept that is not a candidate, meets its rows' concept needs and holds on the
known facts with at least one dependency is in `conditional`. Bound concepts union the
dependencies of their usable rows (two rows needing different answers to one fact never
hold); a concept with an own `needs_review` row is never conditional. An unbound concept
takes its best conditionally met general row (score high first, then fewer dependencies,
then rule id). A battery "no" with an inverter dependency is impossible and dropped. The
score counts the open conditions too; `conditional` is ordered like `candidates`.
`status`, `candidates` and `pending_review` keep their MKC-37 meaning (known facts only).

MKC-317 (decisions 121 to 123): the conditions `several_plants` and `delimitation` read the
PV facts of the same names (answers "yes" / "no"). `asked_questions` keeps their questions
only when a conditional concept depends on them (feature 52).

MKC-365.2 (decision 329): a ranked concept carries every entry of its record's `lbs` that a
matched row lists (`lbs`, in the record's order), each with its provenance and the record's
condition for it (printed by the operator for a stated code; written at extraction for an
inferred one). A record with two codes for one drawing shows both; the advisor picks none. `lbs_code` and `lbs_provenance` are the first of them (MKC-37).
"""

import re
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.advisor.facts import FACT_KEYS, FactKey, SiteFacts
from mkc.advisor.questions import NESTED_UNDER, RESULT_GATED, Question, required_questions
from mkc.advisor.rules import USABLE_STATUSES, Provenance, Rule, RuleStatus, load_rules
from mkc.db.models import Messkonzept
from mkc.extraction.draft import MesskonzeptDraft

MatchStatus = Literal["match", "ambiguous", "none"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Concept(_Frozen):
    """One approved catalogue record (`messkonzept`)."""

    id: int
    concept_key: str
    body: MesskonzeptDraft
    document_hash: str | None = None
    """The record's `messkonzept.document_hash`. The real catalogue's `body.source.document`
    holds no hash (the operator id, or `unknown`), so this is the record's document."""

    @property
    def document(self) -> str:
        """The record's document hash; a fixture without the column falls back to the body."""
        return self.document_hash or self.body.source.document

    @property
    def record_key(self) -> str:
        """`<operator>:<number>`: the catalogue stores the bare number (`1.2`), so two
        operators' concepts share a `concept_key`; rule rows bind by this key."""
        prefix = f"{self.body.operator}:"
        key = self.concept_key
        return key if key.startswith(prefix) else prefix + key


class MatchedRule(_Frozen):
    id: str
    status: RuleStatus
    provenance: Provenance


class LbsOption(_Frozen):
    """One code of the record a matched row lists, as the record holds it (decision 329)."""

    code: str
    provenance: Literal["stated", "inferred"]
    condition: str | None = None


class RankedConcept(_Frozen):
    concept_id: int
    concept_key: str
    number: str
    title: str
    lbs_code: str
    lbs_provenance: Literal["stated", "inferred"]
    score: int
    rules: list[MatchedRule]
    document: str
    page: int
    lbs: list[LbsOption] = []
    """Every code of the record a matched row lists, with its condition (decision 329);
    `lbs_code` and `lbs_provenance` are its first entry."""


class Dependency(_Frozen):
    """An open fact a conditional concept needs, and the answer it needs (MKC-315)."""

    field: FactKey
    value: str


class ConditionalConcept(RankedConcept):
    depends_on: list[Dependency]


class MatchResult(_Frozen):
    status: MatchStatus
    candidates: list[RankedConcept]
    pending_review: list[str] = []
    """Record keys of concepts that would be candidates but wait for a rule review."""
    conditional: list[ConditionalConcept] = []
    """MKC-315: concepts that fit only depending on the answers to open questions."""


CONDITION_FACT: dict[str, FactKey] = {
    "feed_in": "pv.feed_in",
    "generation_metered": "pv.generation_metered",
    "several_plants": "pv.several_plants",
    "delimitation": "pv.delimitation",
    "battery": "battery.present",
    "battery_inverter": "battery.inverter",
    "sve_modul14a": "sve.modul14a",
    "extra_households": "extra_households",
}
"""The fact a rule condition reads; `pv` and `sve` (presence) are never asked."""


def _answer(name: str, wanted: Any) -> str:
    """A condition's wanted value as the answer of the fact's question."""
    if name == "extra_households":
        return "1 or more" if wanted else "0"
    if isinstance(wanted, bool):
        return "yes" if wanted else "no"
    return str(wanted)


def open_facts(facts: SiteFacts) -> set[FactKey]:
    """The facts the advisor may ask: `required_questions`, plus the inverter of an open
    battery and (MKC-317) the plant count of an open generation meter and the delimitation
    of an open plant count, each only while it is unknown."""
    fields = {q.field for q in required_questions(facts)}
    if "battery.present" in fields:
        fields.add("battery.inverter")
    pv = facts.pv
    if pv is not None:
        if "pv.generation_metered" in fields and pv.several_plants is None:
            fields.add("pv.several_plants")
        if "pv.several_plants" in fields and pv.delimitation is None:
            fields.add("pv.delimitation")
    return fields


def _site(facts: SiteFacts) -> dict[str, Any]:
    """Each condition's value for the facts; `None` is unknown and satisfies nothing."""
    pv = facts.pv
    battery = facts.battery
    unknown_battery = "battery.present" in facts.unknown
    households = facts.extra_households
    return {
        "pv": pv is not None,
        "feed_in": pv.feed_in if pv is not None else None,
        "generation_metered": pv.generation_metered if pv is not None else None,
        "several_plants": pv.several_plants if pv is not None else None,
        "delimitation": pv.delimitation if pv is not None else None,
        "battery": None if unknown_battery else battery is not None and battery.present,
        "battery_inverter": battery.inverter if battery is not None and battery.present else None,
        "sve": bool(facts.sve),
        "sve_modul14a": {s.modul14a for s in facts.sve if s.modul14a is not None},
        "extra_households": None if households is None else households > 0,
    }


def _holds(conditions: dict[str, Any], site: dict[str, Any]) -> bool:
    return _depends(conditions, site, set()) == {}


def _depends(
    conditions: dict[str, Any], site: dict[str, Any], open_: set[FactKey]
) -> dict[FactKey, str] | None:
    """The answers the conditions need from open facts ({} when they hold on the known
    facts), or None when a condition fails on a known fact."""
    needed: dict[FactKey, str] = {}
    for name, wanted in conditions.items():
        if _satisfied(name, wanted, site[name]):
            continue
        fact = CONDITION_FACT.get(name)
        if fact is None or fact not in open_:
            return None
        needed[fact] = _answer(name, wanted)
    return needed


def _satisfied(name: str, wanted: Any, value: Any) -> bool:
    if name == "sve_modul14a":
        return bool(wanted in value)
    return value is not None and bool(value == wanted)


def _merge(parts: list[dict[FactKey, str] | None]) -> dict[FactKey, str] | None:
    """The dependencies of several rows together; None if one fails or two disagree."""
    merged: dict[FactKey, str] = {}
    for part in parts:
        if part is None:
            return None
        for fact, value in part.items():
            if merged.setdefault(fact, value) != value:
                return None
    if merged.get("battery.present") == "no" and "battery.inverter" in merged:
        return None
    return merged


def _meets(concept: Concept, rule: Rule) -> bool:
    codes = {lbs.code for lbs in concept.body.lbs}
    purposes = {m.purpose for m in concept.body.meters}
    kinds = {c.kind for c in concept.body.components}
    needs = rule.concept
    return (
        bool(codes & set(rule.lbs))
        and set(needs.meter_purposes) <= purposes
        and set(needs.components) <= kinds
        and not set(needs.no_meter_purposes) & purposes
        and not set(needs.no_components) & kinds
    )


def _natural(number: str) -> tuple[tuple[int, int | str], ...]:
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part) for part in re.findall(r"\d+|\D+", number)
    )


def _ranked(concept: Concept, rules: list[Rule], score: int) -> RankedConcept:
    codes = {code for rule in rules for code in rule.lbs}
    listed = [entry for entry in concept.body.lbs if entry.code in codes]
    options = list(
        dict.fromkeys(
            LbsOption(code=e.code, provenance=e.provenance, condition=e.condition) for e in listed
        )
    )
    lbs = listed[0]
    return RankedConcept(
        concept_id=concept.id,
        concept_key=concept.concept_key,
        number=concept.body.number,
        title=concept.body.title,
        lbs_code=lbs.code,
        lbs_provenance=lbs.provenance,
        score=score,
        rules=[
            MatchedRule(id=r.id, status=r.status, provenance=r.provenance)
            for r in sorted(rules, key=lambda r: r.id)
        ],
        document=concept.document,
        page=concept.body.source.page,
        lbs=options,
    )


def match(
    facts: SiteFacts,
    operator_id: str,
    *,
    rules: Sequence[Rule],
    concepts: Sequence[Concept],
) -> MatchResult:
    """Rank `operator_id`'s concepts for the facts (pure: no database, no model)."""
    if facts.out_of_scope:
        return MatchResult(status="none", candidates=[])
    site = _site(facts)
    open_ = open_facts(facts)
    general = [r for r in rules if r.concept_key is None and r.status in USABLE_STATUSES]
    candidates: list[RankedConcept] = []
    conditional: list[ConditionalConcept] = []
    pending: list[str] = []
    for concept in concepts:
        if concept.body.operator != operator_id:
            continue
        own = [r for r in rules if r.concept_key == concept.record_key]
        if own:
            usable = [r for r in own if r.status in USABLE_STATUSES]
            if not all(_meets(concept, r) for r in usable):
                continue
            needed = _merge([_depends(r.when.conditions(), site, open_) for r in usable])
            if needed is None:
                continue
            held_back = len(usable) < len(own)
            if held_back:
                if not needed:
                    pending.append(concept.record_key)
                continue
            conditions: dict[str, Any] = {}
            for rule in usable:
                conditions |= rule.when.conditions()
            ranked = _ranked(concept, usable, len(conditions))
            if needed:
                conditional.append(_conditional(ranked, needed))
            else:
                candidates.append(ranked)
            continue
        fitting = [r for r in general if _meets(concept, r)]
        met = [r for r in fitting if _holds(r.when.conditions(), site)]
        if met:
            score = max(len(r.when.conditions()) for r in met)
            candidates.append(_ranked(concept, met, score))
            continue
        maybe = [
            (r, needed)
            for r in fitting
            if (needed := _merge([_depends(r.when.conditions(), site, open_)])) is not None
        ]
        if maybe:
            best, needed = min(
                maybe, key=lambda item: (-len(item[0].when.conditions()), len(item[1]), item[0].id)
            )
            ranked = _ranked(concept, [best], len(best.when.conditions()))
            conditional.append(_conditional(ranked, needed))
    candidates.sort(key=_order)
    conditional.sort(key=_order)
    tied = [c for c in candidates if candidates and c.score == candidates[0].score]
    status: MatchStatus = "none" if not candidates else "match" if len(tied) == 1 else "ambiguous"
    return MatchResult(
        status=status,
        candidates=candidates,
        pending_review=sorted(set(pending)),
        conditional=conditional,
    )


def _order(c: RankedConcept) -> tuple[int, tuple[tuple[int, int | str], ...], int]:
    return (-c.score, _natural(c.number), c.concept_id)


def _conditional(ranked: RankedConcept, needed: dict[FactKey, str]) -> ConditionalConcept:
    depends_on = [Dependency(field=k, value=needed[k]) for k in FACT_KEYS if k in needed]
    return ConditionalConcept(**ranked.model_dump(), depends_on=depends_on)


def asked_questions(facts: SiteFacts, result: MatchResult) -> list[Question]:
    """The questions to ask (MKC-317, feature 52, decision 121): `required_questions` without
    a `RESULT_GATED` question no conditional concept depends on. A concept that depends on a
    nested fact (the delimitation) also keeps its parent's question (several plants)."""
    deciding = {d.field for c in result.conditional for d in c.depends_on}
    deciding |= {NESTED_UNDER[f] for f in deciding if f in NESTED_UNDER}
    return [
        q for q in required_questions(facts) if q.field not in RESULT_GATED or q.field in deciding
    ]


def load_concepts(session: Session, operator_id: str | None = None) -> list[Concept]:
    """The approved catalogue records, of one operator or (None) all, ordered by id."""
    query = select(Messkonzept).order_by(Messkonzept.id)
    if operator_id is not None:
        query = query.where(Messkonzept.body["operator"].astext == operator_id)
    return [
        Concept(
            id=row.id,
            concept_key=row.concept_key,
            body=MesskonzeptDraft.model_validate(row.body),
            document_hash=row.document_hash,
        )
        for row in session.scalars(query)
    ]


def match_site(session: Session, facts: SiteFacts, operator_id: str) -> MatchResult:
    """`match` over the stored rule table and the operator's approved catalogue."""
    return match(
        facts, operator_id, rules=load_rules(session), concepts=load_concepts(session, operator_id)
    )


def site_questions(session: Session, facts: SiteFacts) -> list[Question]:
    """The questions for `POST /api/advisor/questions`: `asked_questions` over the stored
    rule table and catalogue. The database is read only when a `RESULT_GATED` question is a
    candidate; the other questions never depend on the operator's concepts."""
    candidates = required_questions(facts)
    if not RESULT_GATED & {q.field for q in candidates}:
        return candidates
    return asked_questions(facts, match_site(session, facts, facts.operator_id))
