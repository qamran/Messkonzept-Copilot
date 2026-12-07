"""MKC-55 mutation pass (test agent, ruling A-55-7): standing rule 13 in E4's scoring, pure.
Tier A: no package, no database.

A limit stops the harness's runs before their last item drafts, so every stopped run in the
E4 tests also has `completed` below the item count, and a scorer that read only `completed`
would pass them (survivor M24). Here the stopped run drafted every item: its case still
fails, and its note names the reason.
"""

from typing import Any

from mkc.eval.e4 import _case


def _arm(run_state: str, stop_reason: str | None) -> dict[str, Any]:
    return {"run_state": run_state, "stop_reason": stop_reason, "completed": 3,
            "repeated_side_effects": 0, "faults_injected": 0, "steps": 6, "cost_eur": 0.0018,
            "wall_s": 0.1, "attempts": 1, "recovery_s": None}  # fmt: skip


def test_a_stopped_run_with_every_item_drafted_still_fails_its_case() -> None:
    case = _case("no_faults", "langgraph", _arm("stopped", "wall_time"), 3, 0)
    assert case["passed"] is False
    assert "wall_time" in case["note"]


def test_the_same_run_finished_passes() -> None:
    case = _case("no_faults", "langgraph", _arm("awaiting_approval", None), 3, 0)
    assert case["passed"] is True
    assert case["note"] == ""
