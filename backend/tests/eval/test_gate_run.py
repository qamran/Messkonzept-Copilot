"""MKC-35 (CI eval gate), red tests: the gate end to end on fakes (rulings H1 to H4).

No live call: every model reply comes from a fake client or an empty replay store.

Pinned interface (the development agent builds it):

`mkc.eval.gate.run_gate(changed, *, baseline, evaluate, client_for, live, max_eur, pr_body)
-> GateResult`

- `changed`: the changed files; `baseline`: a `load_baseline` result; `pr_body`: the PR body.
- `client_for(mode)` builds the model client, `mode` `"replay"` or `"live"`. The gate asks for
  `"replay"` unless prompts or models changed (then `"live"`, and only with `live=True`).
- `evaluate(client)` scores the gate's subset and returns a report-shaped dict
  (`{"metrics": {...}, "cases": [{"key", "passed"}, ...]}`). The gate hands it a client that
  stops at `max_eur` (EUR): no call starts once the spend has reached the cap.
- `GateResult`: `passed: bool`, `ran: bool` (the eval ran), `mode: str | None`,
  `spend_eur` (a number) and `lines: list[str]` (what the job prints).

Outcomes pinned here: an unrelated change skips at EUR 0 and says so; an unarmed baseline
prints "not armed" and passes; prompts or models changed with the live path off run on replay
and a replay miss fails with `gate.MISS_LINE` (MKC-365 changed both: before the arming they
printed "needs the live gate (MKC-365)" and passed); the cost cap stops the run and fails it;
a degraded prompt fails the gate.
"""

import importlib
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from mkc.models.client import ModelClient
from mkc.models.replay import ReplayStore
from mkc.models.types import Message, ModelReply, Usage
from tests.models.test_client import config

GOOD_PROMPT = "Read the cascade from the operator's table. Name every meter."
BAD_PROMPT = "Guess."
KEYS = ["berlin:1", "berlin:2", "berlin:3", "berlin:4"]
PROMPT = "backend/prompts/infer_lbs.v1.md"
EXTRACTION = "backend/src/mkc/extraction/validate.py"


class _LazyGate:
    """`mkc.eval.gate`, imported on first use: before it exists each test fails on the
    import (ModuleNotFoundError) instead of erroring in a fixture."""

    def __getattr__(self, name: str) -> Any:
        return getattr(importlib.import_module("mkc.eval.gate"), name)


@pytest.fixture
def gate() -> ModuleType:
    return _LazyGate()  # type: ignore[return-value]


class FakeClient:
    """Replies PASS to the good prompt and FAIL to any other; each reply costs `cost` EUR."""

    def __init__(self, cost: float = 0.0, fail: Sequence[str] = ()) -> None:
        self.cost, self.fail, self.calls = cost, set(fail), 0

    def chat(self, role: Any, messages: Sequence[Message], *, scope: Any = None) -> ModelReply:
        self.calls += 1
        good = messages[0].content == GOOD_PROMPT and messages[-1].content not in self.fail
        return ModelReply(
            text="PASS" if good else "FAIL",
            usage=Usage(input_tokens=10, output_tokens=2, cost_eur=self.cost),
            model_id="fake:gate",
            latency_ms=0,
        )


def evaluator(prompt: Path, keys: Sequence[str] = KEYS) -> Callable[[Any], dict[str, Any]]:
    """The subset scorer of the tests: one call per case with the prompt file's text."""

    def evaluate(client: Any) -> dict[str, Any]:
        text = prompt.read_text(encoding="utf-8")
        found = []
        for key in keys:
            reply = client.chat(
                "infer_lbs",
                [Message(role="system", content=text), Message(role="user", content=key)],
            )
            found.append({"key": key, "passed": reply.text == "PASS"})
        accuracy = sum(c["passed"] for c in found) / len(found)
        return {"metrics": {"accuracy": accuracy}, "cases": found}

    return evaluate


def never(*_: Any, **__: Any) -> Any:
    raise AssertionError("the gate must not build a client or run the eval here")


def load(gate: ModuleType, tmp_path: Path, recorded: str | None = "synthetic") -> Any:
    path = tmp_path / "baseline.json"
    data = {
        "suite": "gate",
        "recorded": recorded,
        "metrics": {"accuracy": 1.0},
        "tolerance": {"accuracy": 0.25},
        "cases": [{"key": k, "passed": True} for k in KEYS],
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return gate.load_baseline(path)


def prompt_file(tmp_path: Path, text: str = GOOD_PROMPT) -> Path:
    path = tmp_path / "infer_lbs.v1.md"
    path.write_text(text, encoding="utf-8")
    return path


def text_of(result: Any) -> str:
    return "\n".join(result.lines)


def run(gate: ModuleType, changed: list[str], baseline: Any, **kwargs: Any) -> Any:
    args: dict[str, Any] = {
        "evaluate": never,
        "client_for": never,
        "live": False,
        "max_eur": 1.0,
        "pr_body": None,
    }
    return gate.run_gate(changed, baseline=baseline, **{**args, **kwargs})


# --- skip, not armed, needs live ---------------------------------------------------------


@pytest.mark.parametrize("changed", [[], ["README.md", "frontend/src/App.tsx", "docs/x.md"]])
def test_an_unrelated_change_skips_at_zero_eur(gate, tmp_path: Path, changed) -> None:
    result = run(gate, changed, load(gate, tmp_path))
    assert result.passed is True
    assert result.ran is False
    assert result.spend_eur == 0
    assert "skip" in text_of(result).lower()


@pytest.mark.parametrize("changed", [[EXTRACTION], [PROMPT]])
def test_an_unarmed_baseline_says_not_armed_and_passes(gate, tmp_path: Path, changed) -> None:
    result = run(gate, changed, load(gate, tmp_path, recorded=None))
    assert result.passed is True
    assert "not armed" in text_of(result)
    assert result.spend_eur == 0


@pytest.mark.parametrize("changed", [[PROMPT], ["backend/src/mkc/models/models.yaml"]])
def test_prompts_or_models_with_the_live_path_off_run_on_replay(
    gate, tmp_path: Path, changed
) -> None:
    # MKC-365: armed, a prompt or model change runs on replay; its own recordings decide.
    modes: list[str] = []
    fake = FakeClient()
    result = run(
        gate, changed, load(gate, tmp_path), evaluate=evaluator(prompt_file(tmp_path)),
        client_for=lambda mode: modes.append(mode) or fake,
    )  # fmt: skip
    assert modes == ["replay"]
    assert result.passed is True
    assert result.ran is True
    assert "needs the live gate" not in text_of(result)


def test_a_replay_miss_fails_with_the_miss_line_and_does_not_crash(gate, tmp_path: Path) -> None:
    store = ReplayStore(tmp_path / "replay")  # empty: no recordings are committed today
    replay = ModelClient(config(), never, mode="replay", store=store)
    modes: list[str] = []

    def client_for(mode: str) -> Any:
        modes.append(mode)
        return replay

    result = run(
        gate, [EXTRACTION], load(gate, tmp_path),
        evaluate=evaluator(prompt_file(tmp_path)), client_for=client_for,
    )  # fmt: skip
    assert modes == ["replay"]
    assert result.passed is False  # MKC-365: armed, a miss fails (it passed before)
    assert result.spend_eur == 0
    assert gate.MISS_LINE in text_of(result)


# --- the replay path ---------------------------------------------------------------------


def test_an_extraction_change_runs_on_replay_and_passes(gate, tmp_path: Path) -> None:
    modes: list[str] = []
    fake = FakeClient()
    result = run(
        gate, [EXTRACTION], load(gate, tmp_path), evaluate=evaluator(prompt_file(tmp_path)),
        client_for=lambda mode: modes.append(mode) or fake,
    )  # fmt: skip
    assert modes == ["replay"]
    assert result.ran is True
    assert result.mode == "replay"
    assert result.passed is True
    assert fake.calls == len(KEYS)


def test_a_regressed_case_fails_unless_the_pr_accepts_it(gate, tmp_path: Path) -> None:
    fake = FakeClient(fail=["berlin:2"])  # accuracy 0.75: within the tolerance of 0.25
    kwargs = {"evaluate": evaluator(prompt_file(tmp_path)), "client_for": lambda _: fake}
    failed = run(gate, [EXTRACTION], load(gate, tmp_path), **kwargs)
    assert failed.passed is False
    assert "berlin:2" in text_of(failed)
    elsewhere = run(gate, [EXTRACTION], load(gate, tmp_path), pr_body="Fixes `berlin:2`.", **kwargs)
    assert elsewhere.passed is False
    body = "## Accepted changes\n\n- `berlin:2` the table changed\n"
    accepted = run(gate, [EXTRACTION], load(gate, tmp_path), pr_body=body, **kwargs)
    assert accepted.passed is True


# --- the live path, on fakes only --------------------------------------------------------


def test_a_degraded_prompt_fails_the_gate(gate, tmp_path: Path) -> None:
    modes: list[str] = []
    fake = FakeClient()
    result = run(
        gate, [PROMPT], load(gate, tmp_path), live=True,
        evaluate=evaluator(prompt_file(tmp_path, BAD_PROMPT)),
        client_for=lambda mode: modes.append(mode) or fake,
    )  # fmt: skip
    assert modes == ["live"]
    assert result.ran is True
    assert result.passed is False
    assert all(key in text_of(result) for key in KEYS)


def test_the_unchanged_prompt_passes_the_live_gate(gate, tmp_path: Path) -> None:
    fake = FakeClient()
    result = run(
        gate, [PROMPT], load(gate, tmp_path), live=True,
        evaluate=evaluator(prompt_file(tmp_path)), client_for=lambda _: fake,
    )  # fmt: skip
    assert result.passed is True
    assert result.mode == "live"


def test_the_cost_cap_stops_the_live_run(gate, tmp_path: Path) -> None:
    fake = FakeClient(cost=0.01)
    keys = [f"berlin:{n}" for n in range(1, 11)]
    result = run(
        gate, [PROMPT], load(gate, tmp_path), live=True, max_eur=0.025,
        evaluate=evaluator(prompt_file(tmp_path), keys), client_for=lambda _: fake,
    )  # fmt: skip
    assert 1 <= fake.calls <= 3, "no call may start once the spend has reached the cap"
    assert result.passed is False
    assert result.spend_eur == pytest.approx(0.01 * fake.calls)
    shown = text_of(result).lower()
    assert "--max-eur" in shown or "cost cap" in shown
