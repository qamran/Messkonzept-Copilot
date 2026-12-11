"""MKC-35 (CI eval gate), the test agent's gap tests from the mutation pass (ruling H7).

Each test kills a mutant that survived the red tests and the development tests:

- a metric without a tolerance entry fails on any drop (tolerance 0, not a default slack);
- "Accepted changes" reads numbered list items too (`1.` and `2)`), not only bullets;
- a watched data file matches by its exact name, so `rules.yaml.bak` does not run the gate;
- a replay miss that `evaluate` raises itself (not through the gate's client) still gives
  the miss line and fails (MKC-365; before the arming it passed with "needs the live gate"),
  not a crash on a missing report;
- the gate's client caps and watches every model call method, `vision` included (the
  extraction's page images go through it).
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from mkc.eval import gate
from mkc.models.types import ModelReply, ReplayMiss, Usage

EXTRACTION = "backend/src/mkc/extraction/validate.py"


def _baseline(tmp_path: Path, *, tolerance: dict[str, float]) -> gate.Baseline:
    path = tmp_path / "baseline.json"
    data = {
        "suite": "gate",
        "recorded": "synthetic",
        "metrics": {"accuracy": 0.5},
        "tolerance": tolerance,
        "cases": [{"key": "berlin:1", "passed": True}],
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return gate.load_baseline(path)


def _report(accuracy: float) -> dict[str, Any]:
    return {"metrics": {"accuracy": accuracy}, "cases": [{"key": "berlin:1", "passed": True}]}


@pytest.mark.parametrize(("now", "passed"), [(0.5, True), (0.49, False)])
def test_a_metric_without_a_tolerance_fails_on_any_drop(
    tmp_path: Path, now: float, passed: bool
) -> None:
    result = gate.compare(_baseline(tmp_path, tolerance={}), _report(now), accepted=set())
    assert result.passed is passed


def test_accepted_changes_reads_numbered_items() -> None:
    body = "## Accepted changes\n\n1. `berlin:1` reason\n2) snh:2.3 reason\n"
    assert gate.accepted_changes(body) == {"berlin:1", "snh:2.3"}


@pytest.mark.parametrize(
    "path", ["backend/data/rules.yaml.bak", "backend/data/lbs_structures.yaml.orig"]
)
def test_a_watched_data_file_matches_by_its_exact_name(path: str) -> None:
    changes = gate.classify([path])
    assert changes.areas == set()
    assert changes.run is False


def test_a_replay_miss_raised_by_evaluate_itself_fails_with_the_miss_line(tmp_path: Path) -> None:
    def evaluate(_client: Any) -> dict[str, Any]:
        raise ReplayMiss("no stored reply")

    result = gate.run_gate(
        [EXTRACTION], baseline=_baseline(tmp_path, tolerance={"accuracy": 0.1}),
        evaluate=evaluate, client_for=lambda _: object(), live=False, max_eur=1.0, pr_body=None,
    )  # fmt: skip
    assert result.passed is False
    assert result.ran is True
    assert gate.MISS_LINE in "\n".join(result.lines)


class _FourMethods:
    """A client with the four model call methods; each costs EUR 0.5 or misses on replay."""

    def __init__(self, *, miss: bool = False) -> None:
        self.miss = miss
        self.calls = 0

    def _reply(self, *_: Any, **__: Any) -> ModelReply:
        self.calls += 1
        if self.miss:
            raise ReplayMiss("no stored reply")
        return ModelReply(
            text="ok",
            usage=Usage(input_tokens=1, output_tokens=1, cost_eur=0.5),
            model_id="fake:gate",
            latency_ms=0,
        )

    chat = chat_with_tools = vision = chat_structured = _reply


METHODS: Sequence[str] = ("chat", "chat_with_tools", "vision", "chat_structured")


@pytest.mark.parametrize("method", METHODS)
def test_every_call_method_counts_toward_the_cap(method: str) -> None:
    inner = _FourMethods()
    capped = gate.CappedClient(inner, max_eur=0.5)
    getattr(capped, method)("role", [])
    assert capped.spend_eur == pytest.approx(0.5)
    with pytest.raises(gate.CostCapReached):
        getattr(capped, method)("role", [])
    assert inner.calls == 1
    assert capped.capped is True


@pytest.mark.parametrize("method", METHODS)
def test_every_call_method_remembers_a_replay_miss(method: str) -> None:
    capped = gate.CappedClient(_FourMethods(miss=True), max_eur=1.0)
    with pytest.raises(ReplayMiss):
        getattr(capped, method)("role", [])
    assert capped.missed is True
