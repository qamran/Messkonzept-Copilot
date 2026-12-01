"""E1: extraction against the verified gold, and the naive baseline (MKC-31.2, design 11.4).

Every gold key of the report is a case. A key without a draft (a failed extraction) is a
miss, not an exclusion (coordinator ruling 2), so the report gives both set sizes. Drafts
of keys outside the gold (a dev key drafted in the same run) are ignored.

The baseline is MKC-22's naive pdftotext reading (`mkc.extraction.naive`, decision 77). It
reads only the LBS table, so it is scored on the `lbs` field against the gold's stated codes.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from mkc.eval.metrics import ConceptScore, FieldScore, Summary, aggregate, compare, score_concept
from mkc.extraction.naive import naive_tables
from mkc.gold.split import concept_key


@dataclass(frozen=True)
class E1Case:
    key: str
    drafted: bool
    passed: bool
    score: ConceptScore


@dataclass(frozen=True)
class E1Result:
    set_sizes: dict[str, int]
    cases: list[E1Case]
    summary: Summary


def score_e1(gold: Mapping[str, Mapping[str, Any]], drafts: Mapping[str, Any]) -> E1Result:
    """Each gold key's draft (or none) against its gold payload."""
    cases, scores = [], []
    for key, payload in gold.items():
        draft = drafts.get(key)
        score = score_concept(payload, draft)
        scores.append(score)
        cases.append(E1Case(key=key, drafted=draft is not None, passed=score.exact, score=score))
    drafted = sum(1 for c in cases if c.drafted)
    return E1Result(
        set_sizes={"gold": len(cases), "drafted": drafted}, cases=cases, summary=aggregate(scores)
    )


def naive_lbs(pdf: bytes, operator_id: str) -> dict[str, set[str]]:
    """Concept key -> the codes the baseline's LBS rows pair with that concept."""
    found: dict[str, set[str]] = {}
    for row in naive_tables(pdf, "lbs"):
        for number in row.concepts:
            if row.code:
                found.setdefault(concept_key(operator_id, number), set()).add(row.code)
    return found


def stated_codes(payload: Mapping[str, Any]) -> set[str]:
    return {str(e["code"]) for e in payload.get("lbs") or [] if e.get("provenance") == "stated"}


def score_lbs(gold: Mapping[str, Mapping[str, Any]], found: Mapping[str, set[str]]) -> FieldScore:
    """The baseline's codes against each gold key's stated codes, summed over the gold keys."""
    scores = [compare(stated_codes(p), found.get(k, set())) for k, p in gold.items()]
    return FieldScore(
        tp=sum(s.tp for s in scores), fp=sum(s.fp for s in scores), fn=sum(s.fn for s in scores)
    )
