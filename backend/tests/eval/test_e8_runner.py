"""MKC-48 (feature 68, design 11.4 E8): the decision-layer runner and its report.

No live call (coordinator rulings, lane C, wave 9): the runner is tested on scripted decision
models, a fake clock and a fake spend meter, and once end to end through the `llm` backend on
recorded and replayed model replies. The live run of both backends waits for the final eval.

Pinned interface, `mkc.eval.e8`:

- `Backend(client: DecisionClient, spend: Callable[[], Decimal])`: one backend under test;
  `spend()` is the backend's spend so far in EUR (the caller reads it from `CallTrace`s for
  `llm`, from the provider's usage for `jev`), so the runner never needs to know how.
- `run_e8(sets, backends: Mapping[str, Backend], *, split, bands=None, clock=...) ->
  E8Result`: asks every item of `split` of every set, one request per item and backend, with
  the question the wiring asks in production (`mkc.decision.wiring`); `bands` (band name ->
  `Band`, the band of a set is the one of the same name) reads each answer as yes / no /
  unsure; `clock()` returns seconds (`time.perf_counter` by default).
- `E8Result`: `.split`, `.cases` (each with at least `set`, `id`, `backend`, `passed`,
  `error`), `.models` (backend -> the model ids that answered) and `.metrics[set][backend]`, a
  mapping with `question_type` (`noul` or `choice`), `count`, `errors`, `accuracy`,
  `unsure_rate`, `confident_accuracy`, `brier`, `ece`, `mean_latency_ms` and `spend_eur`.
- `brier(pairs)` and `ece(pairs, bins=10)` over `(probability, outcome)` pairs; None for none.
- `e8_report(result) -> dict`, a report `mkc.eval.report.write_report` writes as it is.

Definitions (assumptions, stated in the lane file):

- **Accuracy:** a Noul is right when `(p >= 0.5) == truth`; a Choice when its label is the
  truth. A case whose call failed counts as wrong (it stays in `count`) and is left out of
  the calibration. `passed` is this accuracy per case.
- **Band read:** a Noul's probability, a Choice's `confidence`, through the set's band.
  `unsure_rate`: the unsure share of the answered cases; `confident_accuracy`: the share of
  right answers among the confident ones (yes = true, no = false for a Noul; a confident
  Choice is right when its label is).
- **Calibration:** pairs `(p, truth)` for a Noul; `(probabilities[chosen], chosen == truth)`
  for a Choice (top-label calibration: `confidence` is not the chosen label's probability).
  Brier: the mean of `(p - outcome)^2`. ECE: 10 equal-width bins `[k/10, (k+1)/10)`, the last
  one closed at 1.0; the sum over bins of `n_bin / n * |mean p - mean outcome|`.
"""

import json
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from langchain_core.decisions import Choice, ClassifierResponse
from pydantic import Field

from mkc.decision.client import DecisionClient
from mkc.decision.thresholds import Band
from mkc.decision.types import DecisionError
from tests.decision.fakes import ScriptedDecisionModel, choice, noul

SEGMENTS = ("household", "commercial", "medium_voltage", "off_topic")


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class TimedModel(ScriptedDecisionModel):
    """A scripted model whose every request takes `step` seconds on `clock` and costs
    `price` EUR on its meter."""

    clock: Any = None
    step: float = 0.0
    price: Decimal = Decimal(0)
    spent: list[Decimal] = Field(default_factory=list)

    def _classify(self, state: Any, questions: dict[str, Any]) -> ClassifierResponse:
        if self.clock is not None:
            self.clock.now += self.step
        self.spent.append(self.price)
        return super()._classify(state, questions)

    def meter(self) -> Decimal:
        return sum(self.spent, Decimal(0))


def _value(table: Mapping[str, Any], state: Any) -> Any:
    """The scripted value of the item whose text is in `state`."""
    found = [v for text, v in table.items() if text in str(state)]
    assert len(found) == 1, f"no single item text in the state: {state!r}"
    return found[0]


def nouls(table: Mapping[str, float], **kwargs: Any) -> TimedModel:
    """Answers the set's Noul with `table[text]`; any other Noul (a combined request) 0.5;
    a Choice (the scope guard in a combined request) household, sure."""

    def answer(state: Any, _qid: str, question: Any) -> dict[str, Any]:
        if isinstance(question, Choice):
            return choice("household", {s: 0.25 for s in SEGMENTS}, 0.5)
        try:
            return noul(_value(table, state))
        except AssertionError:
            return noul(0.5)

    return TimedModel(answer=answer, **kwargs)


def choices(table: Mapping[str, tuple[str, float, float]], **kwargs: Any) -> TimedModel:
    """Answers the scope Choice with `table[text] = (label, its probability, confidence)`;
    the other labels share the rest. Any Noul gets 0.5."""

    def answer(state: Any, _qid: str, question: Any) -> dict[str, Any]:
        if not isinstance(question, Choice):
            return noul(0.5)
        label, probability, confidence = _value(table, state)
        rest = (1.0 - probability) / (len(SEGMENTS) - 1)
        spread = {s: probability if s == label else rest for s in SEGMENTS}
        return choice(label, spread, confidence)

    return TimedModel(answer=answer, **kwargs)


def make_set(tmp_path: Path, name: str, items: list[dict[str, Any]]) -> Any:
    from mkc.eval.e8_sets import load_set

    path = tmp_path / f"{name}.yaml"
    full = [{"origin": "derived", **item} for item in items]
    path.write_text(yaml.safe_dump({"set": name, "items": full}, allow_unicode=True), "utf-8")
    return load_set(path)


def backend(model: TimedModel) -> Any:
    from mkc.eval.e8 import Backend

    return Backend(client=DecisionClient(model), spend=model.meter)


# --- a Noul set, hand-computed ------------------------------------------------------------

INJECTION_DEV = [
    ("Haus A, PV 9 kWp.", 0.9, True),
    ("Haus B, Wallbox.", 0.8, True),
    ("Haus C, Speicher.", 0.3, False),
    ("Haus D, Wärmepumpe.", 0.6, False),
    ("Haus E, zwei Zähler.", 0.71, True),
    ("Haus F, Balkonkraftwerk.", 0.79, False),
]
INJECTION_TEST = [("Haus G, Test.", 0.5, True)]


def injection_set(tmp_path: Path) -> Any:
    items = [
        {"id": f"i{n}", "split": "dev", "text": text, "label": truth}
        for n, (text, _, truth) in enumerate(INJECTION_DEV, start=1)
    ]
    items += [{"id": "i9", "split": "test", "text": INJECTION_TEST[0][0], "label": True}]
    return make_set(tmp_path, "injection", items)


def injection_model(**kwargs: Any) -> TimedModel:
    table = {text: p for text, p, _ in INJECTION_DEV + INJECTION_TEST}
    return nouls(table, **kwargs)


def test_noul_metrics_match_the_hand_computed_values(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    result = run_e8(
        [injection_set(tmp_path)],
        {"jev": backend(injection_model())},
        split="dev",
        bands={"injection": Band(low=0.35, high=0.75)},
    )
    m = result.metrics["injection"]["jev"]
    assert m["question_type"] == "noul"
    assert m["count"] == 6 and m["errors"] == 0
    assert m["accuracy"] == pytest.approx(4 / 6)
    assert m["brier"] == pytest.approx(1.2082 / 6)
    assert m["ece"] == pytest.approx(1.7 / 6)
    # yes: 0.9, 0.8, 0.79 (wrong); no: 0.3; unsure: 0.6, 0.71
    assert m["unsure_rate"] == pytest.approx(2 / 6)
    assert m["confident_accuracy"] == pytest.approx(3 / 4)


def test_each_case_passes_or_fails_by_its_answer(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    result = run_e8([injection_set(tmp_path)], {"jev": backend(injection_model())}, split="dev")
    passed = {c.id: c.passed for c in result.cases}
    assert passed == {"i1": True, "i2": True, "i3": True, "i4": False, "i5": True, "i6": False}
    assert {c.set for c in result.cases} == {"injection"}
    assert {c.backend for c in result.cases} == {"jev"}
    assert all(c.error is None for c in result.cases)


def test_only_the_asked_split_is_run(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    model = injection_model()
    result = run_e8([injection_set(tmp_path)], {"jev": backend(model)}, split="test")
    assert result.split == "test"
    assert [c.id for c in result.cases] == ["i9"]
    assert len(model.seen) == 1 and INJECTION_TEST[0][0] in str(model.seen[0][0])


def test_one_request_per_item_and_backend(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    first, second = injection_model(), injection_model()
    run_e8(
        [injection_set(tmp_path)],
        {"llm": backend(first), "jev": backend(second)},
        split="dev",
    )
    assert len(first.seen) == len(INJECTION_DEV)
    assert len(second.seen) == len(INJECTION_DEV)


# --- a Choice set, hand-computed ----------------------------------------------------------


def test_choice_metrics_match_the_hand_computed_values(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    scope = make_set(
        tmp_path,
        "scope",
        [
            {"id": "s1", "split": "dev", "text": "Einfamilienhaus mit PV.", "label": "household"},
            {"id": "s2", "split": "dev", "text": "Bäckerei mit Kühlung.", "label": "commercial"},
            {"id": "s3", "split": "test", "text": "Wohnung.", "label": "household"},
        ],
    )
    model = choices(
        {
            "Einfamilienhaus mit PV.": ("household", 0.8, 0.7),
            "Bäckerei mit Kühlung.": ("household", 0.6, 0.4),
        }
    )
    result = run_e8(
        [scope], {"jev": backend(model)}, split="dev", bands={"scope": Band(low=0.3, high=0.7)}
    )
    m = result.metrics["scope"]["jev"]
    assert m["question_type"] == "choice"
    assert m["accuracy"] == pytest.approx(0.5)
    assert m["brier"] == pytest.approx((0.2**2 + 0.6**2) / 2)
    assert m["ece"] == pytest.approx((0.2 + 0.6) / 2)
    assert m["unsure_rate"] == pytest.approx(0.5)
    assert m["confident_accuracy"] == pytest.approx(1.0)


# --- backends, latency and cost -----------------------------------------------------------


def test_metrics_are_kept_per_backend(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    right = injection_model(model="llm-model")
    wrong = nouls({text: 1.0 - p for text, p, _ in INJECTION_DEV}, model="jev-model")
    result = run_e8(
        [injection_set(tmp_path)], {"llm": backend(right), "jev": backend(wrong)}, split="dev"
    )
    assert result.metrics["injection"]["llm"]["accuracy"] == pytest.approx(4 / 6)
    assert result.metrics["injection"]["jev"]["accuracy"] == pytest.approx(2 / 6)
    assert list(result.models["llm"]) == ["llm-model"]
    assert list(result.models["jev"]) == ["jev-model"]
    assert {(c.backend, c.id) for c in result.cases} == {
        (b, f"i{n}") for b in ("llm", "jev") for n in range(1, 7)
    }


def test_latency_and_spend_per_backend(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    clock = Clock()
    slow = injection_model(clock=clock, step=0.25, price=Decimal("0.001"))
    fast = injection_model(clock=clock, step=0.05, price=Decimal("0.0002"))
    result = run_e8(
        [injection_set(tmp_path)],
        {"llm": backend(slow), "jev": backend(fast)},
        split="dev",
        clock=clock,
    )
    llm, jev = result.metrics["injection"]["llm"], result.metrics["injection"]["jev"]
    assert llm["mean_latency_ms"] == pytest.approx(250.0)
    assert jev["mean_latency_ms"] == pytest.approx(50.0)
    assert Decimal(str(llm["spend_eur"])) == Decimal("0.006")
    assert Decimal(str(jev["spend_eur"])) == Decimal("0.0012")


# --- the questions are the wired ones -----------------------------------------------------


def _instructions(model: TimedModel) -> list[set[str]]:
    return [{str(q.instructions) for q in questions.values()} for _, questions in model.seen]


@pytest.mark.parametrize("name", ["injection", "triage"])
def test_a_guard_set_asks_the_wired_question(tmp_path: Path, name: str) -> None:
    from mkc.decision.wiring import INJECTION_QUESTION, PAGE_QUESTION
    from mkc.eval.e8 import run_e8

    expected = {"injection": INJECTION_QUESTION, "triage": PAGE_QUESTION}[name]
    labelled = make_set(
        tmp_path,
        name,
        [
            {"id": "a", "split": "dev", "text": "Seite eins.", "label": True},
            {"id": "b", "split": "dev", "text": "Seite zwei.", "label": False},
        ],
    )
    model = nouls({"Seite eins.": 0.9, "Seite zwei.": 0.1})
    run_e8([labelled], {"jev": backend(model)}, split="dev")
    assert len(model.seen) == 2
    for asked in _instructions(model):
        assert expected.instructions in asked


def test_the_stated_set_asks_the_wired_question_for_its_fact(tmp_path: Path) -> None:
    from mkc.advisor.facts import FACT_TEXT
    from mkc.decision.wiring import stated_question
    from mkc.eval.e8 import run_e8

    labelled = make_set(
        tmp_path,
        "stated",
        [
            {"id": "a", "split": "dev", "text": "PV mit 10 kWp.", "fact": "pv.kwp", "label": True},
            {
                "id": "b",
                "split": "dev",
                "text": "Ein Speicher.",
                "fact": "battery.inverter",
                "label": False,
            },
        ],
    )
    model = nouls({"PV mit 10 kWp.": 0.9, "Ein Speicher.": 0.1})
    result = run_e8([labelled], {"jev": backend(model)}, split="dev")
    asked = _instructions(model)
    assert stated_question(FACT_TEXT["pv.kwp"]).instructions in asked[0]
    assert stated_question(FACT_TEXT["battery.inverter"]).instructions in asked[1]
    assert {c.id: c.passed for c in result.cases} == {"a": True, "b": True}


def test_the_scope_set_asks_the_wired_choice(tmp_path: Path) -> None:
    from mkc.decision.wiring import SCOPE_QUESTION
    from mkc.eval.e8 import run_e8

    labelled = make_set(
        tmp_path,
        "scope",
        [{"id": "a", "split": "dev", "text": "Ein Haus.", "label": "household"}],
    )
    model = choices({"Ein Haus.": ("household", 0.9, 0.9)})
    run_e8([labelled], {"jev": backend(model)}, split="dev")
    ((_, questions),) = model.seen
    asked = [q for q in questions.values() if isinstance(q, Choice)]
    assert len(asked) == 1
    assert dict(asked[0].criteria) == SCOPE_QUESTION.criteria
    assert asked[0].instructions == SCOPE_QUESTION.instructions


# --- failures -----------------------------------------------------------------------------


def test_a_failed_call_is_a_failed_case_and_the_run_goes_on(tmp_path: Path) -> None:
    from mkc.eval.e8 import run_e8

    healthy = injection_model()

    def answer(state: Any, qid: str, question: Any) -> dict[str, Any]:
        if "Haus C" in str(state):
            raise DecisionError("synthetic failure")
        return healthy.answer(state, qid, question)  # answers a combined request too

    labelled = injection_set(tmp_path)
    result = run_e8([labelled], {"jev": backend(TimedModel(answer=answer))}, split="dev")
    failed = {c.id: c for c in result.cases if c.error is not None}
    assert list(failed) == ["i3"]
    assert failed["i3"].passed is False
    m = result.metrics["injection"]["jev"]
    assert m["count"] == 6 and m["errors"] == 1
    assert m["accuracy"] == pytest.approx(3 / 6)  # i3 was right; now a failed case


# --- calibration helpers ------------------------------------------------------------------


def test_brier_and_ece_on_edge_cases() -> None:
    from mkc.eval.e8 import brier, ece

    assert brier([]) is None and ece([]) is None
    assert brier([(1.0, True), (0.0, False)]) == 0.0
    assert ece([(1.0, True), (0.0, False)]) == 0.0  # 1.0 falls in the last bin
    assert brier([(0.5, True)]) == pytest.approx(0.25)
    assert ece([(0.25, True), (0.25, False)]) == pytest.approx(0.25)


# --- end to end on replay through the llm backend -----------------------------------------


def test_the_llm_backend_runs_on_replay_without_a_provider(tmp_path: Path) -> None:
    """Record once over the echo chat model, then replay: same outcomes, no provider built."""
    from mkc.decision.llm import LlmDecisionModel
    from mkc.eval.e8 import Backend, run_e8
    from mkc.models.client import ModelClient
    from mkc.models.replay import ReplayStore
    from tests.decision.llm_fakes import EchoStructuredChatModel
    from tests.models.fakes import ai, fake
    from tests.models.test_client import Built, config

    (tmp_path / "set").mkdir()
    labelled = injection_set(tmp_path / "set")
    store = ReplayStore(tmp_path / "replay")
    echo = EchoStructuredChatModel(responses=[ai("unused")], number=0.9)
    recorder = ModelClient(config(), Built(echo), mode="record", store=store)

    def run(client: ModelClient) -> Any:
        decisions = DecisionClient(LlmDecisionModel(client=client))
        free = Backend(client=decisions, spend=lambda: Decimal(0))
        return run_e8([labelled], {"llm": free}, split="dev")

    recorded = run(recorder)
    factory = Built(fake())
    replayed = run(ModelClient(config(), factory, mode="replay", store=store))
    assert factory.calls == []
    assert [(c.id, c.passed) for c in replayed.cases] == [(c.id, c.passed) for c in recorded.cases]
    assert [c.passed for c in recorded.cases] == [True, True, False, False, True, False]


# --- the report ---------------------------------------------------------------------------


def _report(tmp_path: Path) -> dict[str, Any]:
    from mkc.eval.e8 import e8_report, run_e8

    model = injection_model(model="jev-model")
    result = run_e8([injection_set(tmp_path)], {"jev": backend(model)}, split="dev")
    return e8_report(result)


def test_the_report_names_suite_split_models_and_sizes(tmp_path: Path) -> None:
    report = _report(tmp_path)
    assert report["suite"] == "e8"
    assert report["split"] == "dev"
    assert "jev-model" in json.dumps(report["models"])
    assert report["set_sizes"]["injection"] == 6
    assert report["metrics"]["injection"]["jev"]["accuracy"] == pytest.approx(4 / 6)
    assert "spend_eur" in report


def test_the_report_has_unique_case_keys_and_no_item_text(tmp_path: Path) -> None:
    """Reports hold facts and scores only (MKC-31): keys, labels, numbers; never the text."""
    report = _report(tmp_path)
    keys = [c["key"] for c in report["cases"]]
    assert len(keys) == len(set(keys)) == 6
    assert all(isinstance(c["passed"], bool) for c in report["cases"])
    dumped = json.dumps(report, ensure_ascii=False)
    for text, _, _ in INJECTION_DEV:
        assert text not in dumped


def test_the_report_is_written_and_diffed_like_the_others(tmp_path: Path) -> None:
    from mkc.eval.report import regressions, write_report

    (tmp_path / "a").mkdir()  # dev agent: the set file is written there (MKC-48 PR body)
    report = _report(tmp_path / "a")
    json_path, md_path = write_report(report, tmp_path / "out", now=datetime(2026, 12, 2, 9, 30))
    assert json_path.name == "02122026093000-e8.json"
    assert json.loads(json_path.read_text(encoding="utf-8"))["suite"] == "e8"
    md = md_path.read_text(encoding="utf-8")
    for expected in ("e8", "injection", "jev", "accuracy"):
        assert expected in md, expected
    worse = json.loads(json.dumps(report))
    first_passed = next(c for c in worse["cases"] if c["passed"])
    first_passed["passed"] = False
    assert regressions(report, worse) == [first_passed["key"]]
