"""Field-level metrics for one concept, their micro-average, and top-k (MKC-31.1, design 11.4).

A concept's fields are compared as sets of facts, with all whitespace ignored (line breaks
included, decision 102 (18)):

- `title`: the title; `applications`, `footnotes`: each entry's whole text (a footnote is
  paired by its whole text, marker included, so marker-only agreement is no match, decision
  105); `meters`: the labels; `upstream`: each meter's (label, upstream label);
  `components`: each (kind, meter it hangs on), counted: a multiset, because the gold
  records `WR` wherever it is drawn (decision 102 (13)), so two on one meter against one
  read is a miss (decision 107 (7)); `lbs`: the codes. Meters stay a set: repeated
  identical labels are recorded once (decision 102 (20)).
- Not scored: `operator`, `number`, `source` and an LBS entry's `condition` and `rationale`.
  The extractor writes the operator id, its own source and rationale where the gold has the
  printed name and the document hash, so they would differ by construction.

`precision` is None when nothing was predicted, `recall` None when the gold has no fact.
A missing draft (a failed extraction) scores every gold fact as a miss (coordinator ruling 2).
"""

import re
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

FIELDS = ("title", "applications", "meters", "upstream", "components", "lbs", "footnotes")


def norm(value: object) -> str:
    """The text with every whitespace character removed."""
    return re.sub(r"\s", "", str(value))


@dataclass(frozen=True)
class FieldScore:
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float | None:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else None

    @property
    def recall(self) -> float | None:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else None

    def as_json(self) -> dict[str, Any]:
        return {"tp": self.tp, "fp": self.fp, "fn": self.fn,
                "precision": self.precision, "recall": self.recall}  # fmt: skip


def compare(gold: Iterable[object], predicted: Iterable[object]) -> FieldScore:
    """Two collections of facts as true positives, false positives and false negatives;
    each fact counts as often as it occurs (pass a set to count it once)."""
    g, p = Counter(gold), Counter(predicted)
    return FieldScore(tp=sum((g & p).values()), fp=sum((p - g).values()), fn=sum((g - p).values()))


@dataclass(frozen=True)
class ConceptScore:
    fields: dict[str, FieldScore]
    exact: bool


@dataclass(frozen=True)
class Summary:
    fields: dict[str, FieldScore]
    exact_match: float | None
    count: int


def _meters(body: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return list(body.get("meters") or [])


_FACTS: dict[str, Callable[[Mapping[str, Any]], Collection[object]]] = {
    "title": lambda b: {norm(b["title"])} if b.get("title") else set(),
    "applications": lambda b: {norm(a) for a in b.get("applications") or []},
    "meters": lambda b: {norm(m["label"]) for m in _meters(b)},
    "upstream": lambda b: {
        (norm(m["label"]), None if m.get("upstream") is None else norm(m["upstream"]))
        for m in _meters(b)
    },
    "components": lambda b: [
        (str(c["kind"]), norm(c["attached_to"])) for c in b.get("components") or []
    ],
    "lbs": lambda b: {norm(e["code"]) for e in b.get("lbs") or []},
    "footnotes": lambda b: {norm(f) for f in b.get("footnotes") or []},
}


def facts(body: Mapping[str, Any], name: str) -> Collection[object]:
    """The facts of one scored field of a draft-shaped dict."""
    return _FACTS[name](body)


def score_concept(gold: Mapping[str, Any], predicted: Mapping[str, Any] | None) -> ConceptScore:
    """Every scored field of `predicted` against `gold`; None is a miss of every gold fact."""
    fields = {
        name: compare(facts(gold, name), () if predicted is None else facts(predicted, name))
        for name in FIELDS
    }
    exact = predicted is not None and all(f.fp == 0 and f.fn == 0 for f in fields.values())
    return ConceptScore(fields=fields, exact=exact)


def aggregate(scores: Sequence[ConceptScore]) -> Summary:
    """The sums of `tp`, `fp` and `fn` per field (micro-average) and the exact-match rate."""
    fields = {
        name: FieldScore(
            tp=sum(s.fields[name].tp for s in scores),
            fp=sum(s.fields[name].fp for s in scores),
            fn=sum(s.fields[name].fn for s in scores),
        )
        for name in FIELDS
    }
    exact = sum(1 for s in scores if s.exact) / len(scores) if scores else None
    return Summary(fields=fields, exact_match=exact, count=len(scores))


def top_k(ranked: Sequence[str], truth: Iterable[str], k: int) -> bool:
    """Whether a truth code is among the first `k` of a ranked list."""
    return bool(set(ranked[:k]) & set(truth))


def top_k_accuracy(pairs: Sequence[tuple[Sequence[str], Iterable[str]]], k: int) -> float:
    """The share of `(ranked, truth)` pairs with a top-k hit (0.0 for no pairs)."""
    return sum(top_k(r, t, k) for r, t in pairs) / len(pairs) if pairs else 0.0
