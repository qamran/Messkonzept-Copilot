"""MKC-572.2 mutation pass: gap tests for the scoring mutants the other eval tests let through.

Each test names the mutant it kills (the table in the wave notes, `mut-572.2-scoring.md`):

- M11 (`mkc.eval.e3._top1`): `status == "match"` with more than one shown concept read as a
  top-1 answer (the rule: exactly one confirmed concept);
- M16 (`mkc.eval.e4._case`): a run stopped by a limit passing its case when every other
  count looks finished;
- M27, M28, M32 (`mkc.eval.runner.e9_report`): the run-level E9 rates divided by the wrong
  count (valid calls by items, completed items by calls, the steps by one item fewer).
"""

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from mkc.advisor.explain import Recommendation
from mkc.eval import runner
from mkc.eval.e3 import run_e3
from mkc.eval.e4 import _case
from mkc.harness.states import RunState
from tests.advisor.scenarios import OPERATOR
from tests.eval.test_e3_runner import APPROVED, advise, scenario_set
from tests.eval.test_e9 import turn


def test_a_match_showing_two_concepts_is_no_top1_answer(tmp_path: Path) -> None:
    """M11: t1's recommendation with its expected concept shown twice under `match`."""

    def doubled(scenario: Any) -> Recommendation:
        rec = advise(scenario)
        return rec.model_copy(update={"concepts": [*rec.concepts, *rec.concepts]})

    result = run_e3([scenario_set(tmp_path, ("t1",))], doubled, concepts=APPROVED, split="test")

    assert [(c.top1, c.passed) for c in result.cases] == [(None, False)]
    assert result.metrics[OPERATOR]["top1_concept"] == pytest.approx(0.0)


def _arm(state: RunState) -> dict[str, Any]:
    """An arm whose counts all look finished: every item drafted, nothing repeated, every
    planned fault fired."""
    return {
        "run_state": state, "stop_reason": "max_steps", "completed": 2, "steps": 4,
        "cost_eur": 0.01, "wall_s": 1.0, "attempts": 1, "repeated_side_effects": 0,
        "recovery_s": None, "faults_injected": 1,
    }  # fmt: skip


def test_a_stopped_run_never_passes_its_case() -> None:
    """M16: the stop alone fails the case; the same counts on a finished run pass."""
    stopped = _case("kill_after_save", "full", _arm(RunState.STOPPED), 2, 1)
    finished = _case("kill_after_save", "full", _arm(RunState.DONE), 2, 1)

    assert stopped["passed"] is False
    assert stopped["note"] == "run stopped: max_steps; not scored as finished"
    assert finished["passed"] is True


A, B = "stromnetz-berlin:4.4", "stromnetz-berlin:5.1"


def test_the_e9_rates_use_their_own_denominators(monkeypatch: pytest.MonkeyPatch) -> None:
    """M27, M28, M32: two items, four calls, three turns, so items, calls and turns differ.

    A: two turns, `read_diagram` then a saved draft (completed). B: one turn with two calls,
    `extract_text` refused with `invalid_args` and an unknown tool."""
    b_turn = turn("extract_text", "invalid_args", cost="0.04")
    unknown = turn("web_search", "unknown_tool")
    b_turn["tool_results"] += unknown["tool_results"]
    turns = {A: [turn("read_diagram", cost="0.01"), turn("save_draft", cost="0.02")], B: [b_turn]}
    items = {k: SimpleNamespace(failure_reason=None) for k in turns}
    monkeypatch.setattr(runner, "side_keys", lambda side: [A, B])
    monkeypatch.setattr(runner, "_stored_run", lambda s, r, keys: (items, turns, {"run_id": r}))

    report = runner.e9_report(None, 7, "test")  # type: ignore[arg-type]

    metrics = report["metrics"]
    assert report["set_sizes"] == {"items": 2, "completed": 1}
    assert metrics["completion_rate"] == pytest.approx(1 / 2)  # completed items / items
    assert metrics["valid_args_rate"] == pytest.approx(3 / 4)  # valid calls / calls
    assert metrics["tool_choice_accuracy"] == pytest.approx(3 / 4)
    assert metrics["mean_steps"] == pytest.approx(3 / 2)  # turns / items
    assert Decimal(str(metrics["mean_cost_eur"])) == Decimal("0.035")
    assert metrics["refused"] == 1
