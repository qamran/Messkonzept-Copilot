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
"""

import re
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.advisor.facts import SiteFacts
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


class MatchResult(_Frozen):
    status: MatchStatus
    candidates: list[RankedConcept]
    pending_review: list[str] = []
    """Record keys of concepts that would be candidates but wait for a rule review."""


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
        "battery": None if unknown_battery else battery is not None and battery.present,
        "battery_inverter": battery.inverter if battery is not None and battery.present else None,
        "sve": bool(facts.sve),
        "sve_modul14a": {s.modul14a for s in facts.sve if s.modul14a is not None},
        "extra_households": None if households is None else households > 0,
    }


def _holds(conditions: dict[str, Any], site: dict[str, Any]) -> bool:
    for name, wanted in conditions.items():
        value = site[name]
        if name == "sve_modul14a":
            if wanted not in value:
                return False
        elif value is None or value != wanted:
            return False
    return True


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
    lbs = next(entry for entry in concept.body.lbs if entry.code in codes)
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
    general = [r for r in rules if r.concept_key is None and r.status in USABLE_STATUSES]
    candidates: list[RankedConcept] = []
    pending: list[str] = []
    for concept in concepts:
        if concept.body.operator != operator_id:
            continue
        own = [r for r in rules if r.concept_key == concept.record_key]
        if own:
            usable = [r for r in own if r.status in USABLE_STATUSES]
            conditions: dict[str, Any] = {}
            for rule in usable:
                conditions |= rule.when.conditions()
            holds = all(_meets(concept, r) and _holds(r.when.conditions(), site) for r in usable)
            if not holds:
                continue
            if len(usable) < len(own):
                pending.append(concept.record_key)
            elif usable:
                candidates.append(_ranked(concept, usable, len(conditions)))
            continue
        met = [r for r in general if _meets(concept, r) and _holds(r.when.conditions(), site)]
        if met:
            score = max(len(r.when.conditions()) for r in met)
            candidates.append(_ranked(concept, met, score))
    candidates.sort(key=lambda c: (-c.score, _natural(c.number), c.concept_id))
    tied = [c for c in candidates if candidates and c.score == candidates[0].score]
    status: MatchStatus = "none" if not candidates else "match" if len(tied) == 1 else "ambiguous"
    return MatchResult(status=status, candidates=candidates, pending_review=sorted(set(pending)))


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
