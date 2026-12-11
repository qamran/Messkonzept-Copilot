"""MKC-35 (CI eval gate), the development agent's red tests beyond the pinned ones.

- Missing data is no pass: a baseline metric the current report lacks counts as dropped, and
  a case that passed in the baseline but is missing now counts as regressed.
- Swallowed errors: the real harness catches a model error and fails the item, so `evaluate`
  returns a report instead of raising. The client the gate hands to `evaluate` remembers a
  replay miss and a reached cost cap, so the gate fails with the miss line (MKC-365; it said
  "needs the live gate" and passed before the arming) or on the cap (ruling H8), not with a
  list of false regressions.
- The cost cap's error is no transient model error (the harness would retry it).
"""

import importlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from mkc.models.client import ModelClient
from mkc.models.replay import ReplayStore
from mkc.models.types import Message, ModelError, ModelReply, TransientModelError, Usage
from tests.models.test_client import config


class _LazyGate:
    def __getattr__(self, name: str) -> Any:
        return getattr(importlib.import_module("mkc.eval.gate"), name)


gate: Any = _LazyGate()
KEYS = ["berlin:1", "berlin:2"]
EXTRACTION = "backend/src/mkc/extraction/validate.py"
PROMPT = "backend/prompts/infer_lbs.v1.md"


def _baseline(tmp_path: Path) -> Any:
    path = tmp_path / "baseline.json"
    data = {
        "suite": "gate",
        "recorded": "synthetic",
        "metrics": {"accuracy": 1.0, "recall": 1.0},
        "tolerance": {"accuracy": 0.5, "recall": 0.5},
        "cases": [{"key": k, "passed": True} for k in KEYS],
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return gate.load_baseline(path)


# --- missing data --------------------------------------------------------------------


def test_a_missing_metric_counts_as_dropped(tmp_path: Path) -> None:
    current = {"metrics": {"accuracy": 1.0}, "cases": [{"key": k, "passed": True} for k in KEYS]}
    result = gate.compare(_baseline(tmp_path), current, accepted=set())
    assert result.passed is False
    assert result.dropped == ["recall"]


def test_a_missing_case_counts_as_regressed(tmp_path: Path) -> None:
    current = {
        "metrics": {"accuracy": 1.0, "recall": 1.0},
        "cases": [{"key": KEYS[0], "passed": True}],
    }
    result = gate.compare(_baseline(tmp_path), current, accepted=set())
    assert result.passed is False
    assert result.regressed == ["berlin:2"]


# --- swallowed errors ----------------------------------------------------------------


def _swallowing(keys: Sequence[str] = KEYS) -> Any:
    """A scorer like the real harness: a model error fails the case, nothing is raised."""

    def evaluate(client: Any) -> dict[str, Any]:
        found = []
        for key in keys:
            try:
                reply = client.chat("infer_lbs", [Message(role="user", content=key)])
                found.append({"key": key, "passed": reply.text == "PASS"})
            except ModelError:
                found.append({"key": key, "passed": False})
        accuracy = sum(c["passed"] for c in found) / len(found)
        return {"metrics": {"accuracy": accuracy, "recall": accuracy}, "cases": found}

    return evaluate


def _never(*_: Any) -> ModelReply:
    raise AssertionError("no live model in a replay test")


def test_a_swallowed_replay_miss_still_fails_with_the_miss_line(tmp_path: Path) -> None:
    replay = ModelClient(config(), _never, mode="replay", store=ReplayStore(tmp_path / "r"))
    result = gate.run_gate(
        [EXTRACTION], baseline=_baseline(tmp_path), evaluate=_swallowing(),
        client_for=lambda _: replay, live=False, max_eur=1.0, pr_body=None,
    )  # fmt: skip
    text = "\n".join(result.lines)
    assert result.passed is False
    assert gate.MISS_LINE in text
    assert "berlin:1" not in text


class _Paid:
    def __init__(self) -> None:
        self.calls = 0

    def chat(self, role: Any, messages: Sequence[Message], *, scope: Any = None) -> ModelReply:
        self.calls += 1
        return ModelReply(
            text="PASS",
            usage=Usage(input_tokens=1, output_tokens=1, cost_eur=0.5),
            model_id="fake:gate",
            latency_ms=0,
        )


def test_a_swallowed_cost_cap_still_fails_the_gate(tmp_path: Path) -> None:
    paid = _Paid()
    result = gate.run_gate(
        [PROMPT], baseline=_baseline(tmp_path), evaluate=_swallowing(["a", "b", "c", "d"]),
        client_for=lambda _: paid, live=True, max_eur=1.0, pr_body=None,
    )  # fmt: skip
    assert paid.calls == 2
    assert result.passed is False
    assert result.spend_eur == pytest.approx(1.0)
    assert "cost cap" in "\n".join(result.lines).lower()


def test_the_cost_cap_error_is_no_transient_error() -> None:
    assert issubclass(gate.CostCapReached, ModelError)
    assert not issubclass(gate.CostCapReached, TransientModelError)


def test_the_capped_client_passes_other_attributes_through() -> None:
    client = ModelClient(config(), _never, mode="live")
    capped = gate.CappedClient(client, max_eur=1.0)
    assert capped.config is client.config
