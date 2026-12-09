"""E8, the decision-layer evaluation (MKC-48, feature 68, design 11.4, decisions 124-126).

`run_e8` asks every item of one split of the labelled sets (`mkc.eval.e8_sets`) through each
backend under test (a `DecisionClient`: `llm`, the fallback, or `jev`) and scores the answers
per set and backend: accuracy, the band's unsure share and the accuracy of the confident
answers, calibration (Brier score and ECE), mean latency and spend.

- **The request production sends** (coordinator ruling 4): `scope`, `stated` and `injection`
  send the advisor's one combined request (`advisor_questions(FACT_TEXT.items())`, however
  many facts it holds) on the item text, and read their own question in it; `triage` sends the
  page question alone, as `triage_pages` does. Latency and spend are the whole request's.
- **Accuracy:** a Noul is right when `(p >= 0.5) == truth`, a Choice when its label is the
  truth. A failed call is a wrong case (it stays in `count`) and has no calibration pair.
- **Bands:** a Noul's probability, a Choice's `confidence`, read through the band named like
  the set: the one given in `bands`, else the band pinned for the model that answered (as the
  wiring reads it). A Choice is confident only on "yes" (the scope guard acts only then).
- **Calibration pairs:** `(p, truth)` for a Noul; `(probabilities[chosen], chosen == truth)`
  for a Choice. ECE uses ten equal-width bins, the last one closed at 1.0.
- **Score** (`review_priority`) has no labelled set in this ticket (coordinator ruling 1):
  the report lists it as not measured.
"""

import math
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from functools import partial
from typing import Any, Literal

from mkc.advisor.facts import FACT_TEXT
from mkc.decision.client import DecisionClient
from mkc.decision.thresholds import Band, Verdict, load_bands
from mkc.decision.types import Decisions, Question
from mkc.decision.wiring import (
    INJECTION_QID,
    PAGE_QID,
    PAGE_QUESTION,
    SCOPE_QID,
    advisor_questions,
    stated_qid,
)
from mkc.eval.e8_sets import Item, Label, LabelledSet
from mkc.models.types import ModelError

QuestionType = Literal["noul", "choice"]
Pair = tuple[float, bool]

SCORE_NOT_MEASURED = (
    "score: not measured. The only Score in production is `review_priority`; it has no "
    "labelled set in MKC-48 (coordinator ruling 1)."
)


@dataclass(frozen=True)
class Backend:
    """One backend under test. `spend()` is its spend so far in EUR (None: not priced);
    `prompt_versions()` the prompt versions its calls sent so far (MKC-595.14; none for a
    backend that sends no prompt of ours)."""

    client: DecisionClient
    spend: Callable[[], Decimal | None]
    prompt_versions: Callable[[], Iterable[str]] = tuple


@dataclass(frozen=True)
class Case:
    """One item asked through one backend. `value` is what the band reads (a Noul's
    probability, a Choice's confidence); `probability` and `outcome` are the calibration pair
    (a Noul: its probability and the truth; a Choice: the chosen label's probability and
    whether it is the truth)."""

    set: str
    id: str
    backend: str
    truth: Label
    passed: bool
    error: str | None = None
    answer: Label | None = None
    value: float | None = None
    probability: float | None = None
    outcome: bool | None = None
    verdict: Verdict | None = None
    model_id: str | None = None
    latency_ms: float = 0.0
    spend_eur: Decimal | None = Decimal(0)

    @property
    def confident(self) -> bool:
        if self.verdict is None:
            return False
        return self.verdict == "yes" if self.set == "scope" else self.verdict != "unsure"

    @property
    def confident_right(self) -> bool:
        if self.set == "scope":
            return self.answer == self.truth
        return (self.verdict == "yes") == self.truth


@dataclass
class E8Result:
    split: str
    cases: list[Case]
    models: dict[str, list[str]]
    metrics: dict[str, dict[str, dict[str, Any]]]
    set_sizes: dict[str, int] = field(default_factory=dict)
    prompt_versions: list[str] = field(default_factory=list)


def question_type(set_name: str) -> QuestionType:
    return "choice" if set_name == "scope" else "noul"


def request(set_name: str, item: Item) -> tuple[dict[str, Question], str]:
    """The questions production sends for an item of `set_name`, and the one scored."""
    if set_name == "triage":
        return {PAGE_QID: PAGE_QUESTION}, PAGE_QID
    questions: dict[str, Question] = dict(advisor_questions(FACT_TEXT.items()))
    if set_name == "scope":
        return questions, SCOPE_QID
    if set_name == "injection":
        return questions, INJECTION_QID
    return questions, stated_qid(str(item.fact))


def _read(
    set_name: str, decided: Decisions, qid: str, truth: Label
) -> tuple[Label, float, float, bool, bool]:
    """(answer, band value, calibration probability, outcome, right) of one answer."""
    if set_name == "scope":
        chosen = decided.choices[qid]
        probability = chosen.probabilities.get(chosen.choice, chosen.confidence)
        right = chosen.choice == truth
        return chosen.choice, chosen.confidence, probability, right, right
    p = decided.nouls[qid].probability
    return p >= 0.5, p, p, bool(truth), (p >= 0.5) == truth


def _delta(before: Decimal | None, after: Decimal | None) -> Decimal | None:
    return None if before is None or after is None else after - before


def _ask(
    labelled: LabelledSet,
    item: Item,
    name: str,
    backend: Backend,
    bands: Mapping[str, Band] | None,
    clock: Callable[[], float],
) -> Case:
    questions, qid = request(labelled.name, item)
    spent, start = backend.spend(), clock()
    case = partial(Case, set=labelled.name, id=item.id, backend=name, truth=item.truth)
    try:
        decided = backend.client.decide(item.text.strip(), questions)
    except ModelError as error:
        latency = (clock() - start) * 1000
        return case(
            passed=False,
            error=type(error).__name__,
            latency_ms=latency,
            spend_eur=_delta(spent, backend.spend()),
        )
    latency = (clock() - start) * 1000
    answer, value, probability, outcome, right = _read(labelled.name, decided, qid, item.truth)
    band = (bands or {}).get(labelled.name) or load_bands(decided.model_id)[labelled.name]
    return case(
        passed=right,
        answer=answer,
        value=value,
        probability=probability,
        outcome=outcome,
        verdict=band.verdict(value),
        model_id=decided.model_id,
        latency_ms=latency,
        spend_eur=_delta(spent, backend.spend()),
    )


def run_e8(
    sets: Iterable[LabelledSet],
    backends: Mapping[str, Backend],
    *,
    split: str,
    bands: Mapping[str, Band] | None = None,
    clock: Callable[[], float] = time.perf_counter,
) -> E8Result:
    """Ask every `split` item of every set through every backend, one request each."""
    cases: list[Case] = []
    sizes: dict[str, int] = {}
    for labelled in sets:
        items = [i for i in labelled.items if i.split == split]
        sizes[labelled.name] = len(items)
        for name, backend in backends.items():
            cases += [_ask(labelled, i, name, backend, bands, clock) for i in items]
    models = {
        name: sorted({c.model_id for c in cases if c.backend == name and c.model_id})
        for name in backends
    }
    metrics = {
        set_name: {
            name: _metrics(set_name, [c for c in cases if c.set == set_name and c.backend == name])
            for name in backends
        }
        for set_name in sizes
    }
    versions = sorted({v for backend in backends.values() for v in backend.prompt_versions()})
    return E8Result(split=split, cases=cases, models=models, metrics=metrics, set_sizes=sizes,
                    prompt_versions=versions)  # fmt: skip


def _share(part: float, whole: int) -> float | None:
    return part / whole if whole else None


def _spend(cases: Sequence[Case]) -> Decimal | None:
    total = Decimal(0)
    for case in cases:
        if case.spend_eur is None:
            return None
        total += case.spend_eur
    return total


def _metrics(set_name: str, cases: Sequence[Case]) -> dict[str, Any]:
    answered = [c for c in cases if c.error is None]
    confident = [c for c in answered if c.confident]
    pairs = calibration_pairs(answered)
    return {
        "question_type": question_type(set_name),
        "count": len(cases),
        "errors": len(cases) - len(answered),
        "accuracy": _share(sum(c.passed for c in cases), len(cases)),
        "unsure_rate": _share(len(answered) - len(confident), len(answered)),
        "confident_accuracy": _share(sum(c.confident_right for c in confident), len(confident)),
        "brier": brier(pairs),
        "ece": ece(pairs),
        "mean_latency_ms": _share(sum(c.latency_ms for c in cases), len(cases)),
        "spend_eur": _spend(cases),
    }


def calibration_pairs(cases: Iterable[Case]) -> list[Pair]:
    """`(probability, outcome)` of the answered cases."""
    return [
        (c.probability, c.outcome)
        for c in cases
        if c.error is None and c.probability is not None and c.outcome is not None
    ]


def brier(pairs: Sequence[Pair]) -> float | None:
    """The mean squared gap between probability and outcome; None for no pairs."""
    if not pairs:
        return None
    return sum((p - float(outcome)) ** 2 for p, outcome in pairs) / len(pairs)


def ece(pairs: Sequence[Pair], bins: int = 10) -> float | None:
    """Expected calibration error over `bins` equal-width bins `[k/bins, (k+1)/bins)`, the last
    one closed at 1.0; None for no pairs."""
    if not pairs:
        return None
    grouped: dict[int, list[Pair]] = {}
    for p, outcome in pairs:
        grouped.setdefault(min(math.floor(p * bins), bins - 1), []).append((p, outcome))
    total = 0.0
    for members in grouped.values():
        mean_p = sum(p for p, _ in members) / len(members)
        mean_outcome = sum(float(o) for _, o in members) / len(members)
        total += len(members) / len(pairs) * abs(mean_p - mean_outcome)
    return total


# --- the report ----------------------------------------------------------------------------


def _json(value: Any) -> Any:
    return str(value) if isinstance(value, Decimal) else value


def _usd(eur: Decimal | None, eur_per_usd: float | None) -> str | None:
    if eur is None or eur_per_usd is None:
        return None
    return str((eur / Decimal(str(eur_per_usd))).quantize(Decimal("0.000000001")))


def e8_report(
    result: E8Result,
    *,
    eur_per_usd: float | None = None,
    mode: str | None = None,
    notes: Sequence[str] = (),
) -> dict[str, Any]:
    """The E8 report for `mkc.eval.report.write_report`: facts and numbers only, never an
    item's text. Spend in EUR; with `eur_per_usd` (the rate of `models.yaml`) the native USD
    amount stands next to it."""
    spend_by_backend = {
        name: _spend([c for c in result.cases if c.backend == name]) for name in result.models
    }
    known = [v for v in spend_by_backend.values() if v is not None]
    total = sum(known, Decimal(0)) if len(known) == len(spend_by_backend) else None
    shape = (
        "scope, stated and injection are read from the advisor's one combined request, so "
        "their latency and spend are the whole request's; triage asks the page question alone"
    )
    return {
        "suite": "e8",
        "split": result.split,
        "mode": mode,
        "models": sorted({m for ids in result.models.values() for m in ids}),
        "backend_models": result.models,
        "prompt_versions": list(result.prompt_versions),
        "set_sizes": result.set_sizes,
        "spend_eur": _json(total),
        "eur_per_usd": eur_per_usd,
        "spend": {
            name: {"eur": _json(eur), "usd": _usd(eur, eur_per_usd)}
            for name, eur in spend_by_backend.items()
        },
        "not_measured": {"score": SCORE_NOT_MEASURED},
        "notes": [shape, SCORE_NOT_MEASURED, *notes],
        "metrics": {
            set_name: {
                name: {k: _json(v) for k, v in values.items()} for name, values in per.items()
            }
            for set_name, per in result.metrics.items()
        },
        "cases": [
            {
                "key": f"{c.set}:{c.backend}:{c.id}",
                "set": c.set,
                "backend": c.backend,
                "truth": c.truth,
                "answer": c.answer,
                "value": c.value,
                "verdict": c.verdict,
                "passed": c.passed,
                "error": c.error,
            }
            for c in result.cases
        ],
    }


# --- tuning on dev (design section 6, decision 125) ----------------------------------------


def _meets(outcomes: Sequence[bool], want: bool, precision: float) -> bool:
    """An empty side meets any precision."""
    return not outcomes or sum(o == want for o in outcomes) / len(outcomes) >= precision


def tune_band(
    pairs: Sequence[Pair], *, fallback: Band, precision: float = 1.0, yes_only: bool = False
) -> Band:
    """The band for `(probability, outcome)` pairs: among the bands whose confident answers
    reach `precision` on each side (of the pairs at or above `high`, the share true; of those
    at or below `low`, the share false), one with the fewest unsure pairs; on a tie the widest
    (the gap between the classes stays unsure). Bounds are observed values, 0 or 1. A side
    with no pair of its class keeps the fallback's bound. `yes_only` (a Choice: only "yes"
    acts) tunes `high` alone and counts every pair below it as unsure. When no band reaches
    `precision`, the fallback stays."""
    if not pairs:
        return fallback
    values = sorted({p for p, _ in pairs} | {0.0, 1.0})
    highs = values if any(o for _, o in pairs) else [fallback.high]
    best: tuple[int, float, Band] | None = None
    for high in highs:
        yes = [o for p, o in pairs if p >= high]
        if not _meets(yes, True, precision):
            continue
        if yes_only:
            lows = [min(fallback.low, high)]
        elif any(not o for _, o in pairs):
            lows = [v for v in values if v < high]
        else:
            lows = [fallback.low] if fallback.low <= high else []
        for low in lows:
            rest = [(p, o) for p, o in pairs if p < high]
            no = [] if yes_only else [o for p, o in rest if p <= low]
            if not _meets(no, False, precision):
                continue
            unsure = len(rest) - len(no)
            key = (unsure, -(high - low))
            if best is None or key < best[:2]:
                best = (unsure, -(high - low), Band(low=low, high=high))
    return best[2] if best is not None else fallback


def _pairs(cases: Iterable[Case]) -> list[Pair]:
    """What a band reads, with the outcome it should predict: a Noul's probability and the
    truth; a Choice's confidence and whether its label is the truth."""
    return [
        (c.value, c.outcome)
        for c in cases
        if c.error is None and c.value is not None and c.outcome is not None
    ]


def tune_bands(result: E8Result, backend: str, *, precision: float = 1.0) -> dict[str, Band]:
    """One band per set of `result`, tuned on `backend`'s answers, with the shipped band as
    the fallback. Only a run on `dev` is tuned on: the test split stays for the report."""
    from mkc.decision.thresholds import DEFAULT_BANDS

    if result.split != "dev":
        raise ValueError(f"bands are tuned on the dev split only, not on {result.split!r}")
    bands = {}
    for set_name in result.metrics:
        cases = [c for c in result.cases if c.set == set_name and c.backend == backend]
        bands[set_name] = tune_band(
            _pairs(cases),
            fallback=DEFAULT_BANDS[set_name],
            precision=precision,
            yes_only=question_type(set_name) == "choice",
        )
    return bands


# --- spend meters (coordinator ruling 3) ---------------------------------------------------


class TraceMeter:
    """A `ModelClient` trace hook that sums the EUR cost of the `llm` backend's calls (on
    replay: the cost recorded with each reply) and notes the prompt versions they sent."""

    def __init__(self) -> None:
        self._eur = Decimal(0)
        self._versions: set[str] = set()

    def __call__(self, trace: Any) -> None:
        if getattr(trace, "prompt_version", None):
            self._versions.add(trace.prompt_version)
        if trace.usage is not None:
            self._eur += Decimal(str(trace.usage.cost_eur))

    def spend(self) -> Decimal:
        return self._eur

    def prompt_versions(self) -> list[str]:
        return sorted(self._versions)


class UsdMeter:
    """The `jev` backend's spend: OpenRouter's `usage.cost` (USD) of each response, read on
    the HTTP client this meter builds (`ClassifierResponse.usage` drops the field), in EUR at
    `eur_per_usd` (the rate of `models.yaml`). A response without a cost makes the spend
    unknown (None), never 0."""

    def __init__(self, *, eur_per_usd: float) -> None:
        self._rate = Decimal(str(eur_per_usd))
        self._usd = Decimal(0)
        self._unpriced = 0

    def http_client(self, *, timeout: float, transport: Any = None) -> Any:
        """The client to pass to `build_decision_model` (`transport`: a test seam)."""
        from mkc.models.providers import decision_http_client

        return decision_http_client(timeout=timeout, on_response=self._read, transport=transport)

    def _read(self, response: Any) -> None:
        response.read()
        try:
            cost = response.json()["usage"]["cost"]
            self._usd += Decimal(str(cost))
        except (ValueError, KeyError, TypeError):
            self._unpriced += 1

    def usd(self) -> Decimal | None:
        return None if self._unpriced else self._usd

    def spend(self) -> Decimal | None:
        usd = self.usd()
        return None if usd is None else usd * self._rate
