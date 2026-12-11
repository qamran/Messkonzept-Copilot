"""MKC-35 (CI eval gate), red tests: baseline, tolerance and per-case regression (ruling H2,
decision 55), and the "Accepted changes" heading of the PR body.

Pinned interfaces (the development agent builds them):

- The repo's baseline file `eval/gate/baseline.json` (JSON):
  `{"suite": str, "recorded": str | null, "metrics": {name: float}, "tolerance": {name:
  float}, "cases": [{"key": str, "passed": bool}, ...]}`. `recorded` null means no recorded
  baseline yet: the gate is not armed (ruling H4; MKC-365 records it). Extra fields are fine.
- `mkc.eval.gate.load_baseline(path: Path) -> Baseline` with `armed: bool`, `metrics`,
  `tolerance` and `cases` as in the file.
- `mkc.eval.gate.compare(baseline, current, *, accepted) -> Verdict`. `current` is report
  shaped (`{"metrics": {...}, "cases": [{"key", "passed"}, ...]}`); `accepted` the keys the PR
  names. `Verdict` has `passed: bool`, `dropped: list[str]` (metrics that fell by more than
  their tolerance; a drop equal to the tolerance is within it), `regressed: list[str]` (cases
  that passed in the baseline and fail now, not accepted), `accepted: list[str]` (such cases
  the PR accepts) and `lines: list[str]` (what the job prints; each regressed key is named).
- `mkc.eval.gate.accepted_changes(body: str | None) -> set[str]`: the keys listed under a
  Markdown heading "Accepted changes" (any level), up to the next heading. A list item's key
  is its first word, with or without backticks.
- `mkc.eval.gate.pr_body(event_path: Path | None) -> str | None`: `pull_request.body` of the
  GitHub event file (no secret needed); None for a push event or no file.
"""

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
REPO_BASELINE = ROOT / "eval" / "gate" / "baseline.json"


class _LazyGate:
    """`mkc.eval.gate`, imported on first use: before it exists each test fails on the
    import (ModuleNotFoundError) instead of erroring in a fixture."""

    def __getattr__(self, name: str) -> Any:
        return getattr(importlib.import_module("mkc.eval.gate"), name)


@pytest.fixture
def gate() -> ModuleType:
    return _LazyGate()  # type: ignore[return-value]


def cases(**passed: bool) -> list[dict[str, Any]]:
    return [{"key": key.replace("_", ":"), "passed": ok} for key, ok in passed.items()]


def baseline_file(
    path: Path,
    *,
    recorded: str | None = "06.12.2026, synthetic (test)",
    metrics: dict[str, float] | None = None,
    tolerance: dict[str, float] | None = None,
    case_list: list[dict[str, Any]] | None = None,
) -> Path:
    data = {
        "suite": "gate",
        "recorded": recorded,
        "metrics": metrics if metrics is not None else {"accuracy": 0.5},
        "tolerance": tolerance if tolerance is not None else {"accuracy": 0.25},
        "cases": case_list if case_list is not None else [],
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def verdict(gate: ModuleType, tmp_path: Path, current: dict[str, Any], accepted=(), **base):
    baseline = gate.load_baseline(baseline_file(tmp_path / "baseline.json", **base))
    return gate.compare(baseline, current, accepted=set(accepted))


# --- the repo's baseline -----------------------------------------------------------------


def test_the_repo_holds_a_baseline_with_a_tolerance(gate: ModuleType) -> None:
    assert REPO_BASELINE.is_file(), "eval/gate/baseline.json is missing"
    baseline = gate.load_baseline(REPO_BASELINE)
    assert baseline.tolerance, "the baseline file needs a tolerance per metric"
    assert all(isinstance(v, int | float) and v >= 0 for v in baseline.tolerance.values())


def test_the_repo_baseline_is_armed_since_mkc_365_recorded_it(gate: ModuleType) -> None:
    assert gate.load_baseline(REPO_BASELINE).armed is True  # MKC-365 (decision 330)


def test_a_recorded_baseline_is_armed(gate: ModuleType, tmp_path: Path) -> None:
    assert gate.load_baseline(baseline_file(tmp_path / "b.json")).armed is True
    unarmed = baseline_file(tmp_path / "u.json", recorded=None)
    assert gate.load_baseline(unarmed).armed is False


# --- tolerance ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "passed"), [(0.125, False), (0.25, True), (0.5, True), (0.75, True)]
)
def test_a_drop_beyond_the_tolerance_fails(gate: ModuleType, tmp_path: Path, now, passed) -> None:
    result = verdict(gate, tmp_path, {"metrics": {"accuracy": now}, "cases": []})
    assert result.passed is passed
    assert result.dropped == ([] if passed else ["accuracy"])


def test_only_the_metric_that_dropped_is_named(gate: ModuleType, tmp_path: Path) -> None:
    result = verdict(
        gate,
        tmp_path,
        {"metrics": {"top1": 0.5, "recall": 0.25}, "cases": []},
        metrics={"top1": 0.5, "recall": 1.0},
        tolerance={"top1": 0.0, "recall": 0.5},
    )
    assert result.passed is False
    assert result.dropped == ["recall"]
    assert any("recall" in line for line in result.lines)


# --- per-case regression (decision 55) ---------------------------------------------------

BASE_CASES = cases(berlin_1=True, berlin_2=True, berlin_3=False)
NOW_CASES = cases(berlin_1=False, berlin_2=True, berlin_3=False)


def _regression(gate: ModuleType, tmp_path: Path, accepted=()):
    current = {"metrics": {"accuracy": 0.25}, "cases": NOW_CASES}
    return verdict(
        gate, tmp_path, current, accepted, tolerance={"accuracy": 0.5}, case_list=BASE_CASES
    )


def test_a_case_that_passed_and_fails_now_fails_the_gate(gate, tmp_path: Path) -> None:
    result = _regression(gate, tmp_path)
    assert result.dropped == [], "the aggregate is within its tolerance"
    assert result.passed is False
    assert result.regressed == ["berlin:1"]
    assert any("berlin:1" in line for line in result.lines)


def test_an_accepted_case_does_not_fail_the_gate(gate, tmp_path: Path) -> None:
    result = _regression(gate, tmp_path, accepted={"berlin:1"})
    assert result.passed is True
    assert result.regressed == []
    assert result.accepted == ["berlin:1"]


def test_accepting_another_case_does_not_help(gate, tmp_path: Path) -> None:
    result = _regression(gate, tmp_path, accepted={"berlin:2", "berlin:3"})
    assert result.passed is False
    assert result.regressed == ["berlin:1"]


def test_a_case_that_failed_before_is_no_regression(gate, tmp_path: Path) -> None:
    current = {"metrics": {"accuracy": 0.5}, "cases": cases(berlin_1=True, berlin_2=True)}
    current["cases"].append({"key": "berlin:3", "passed": False})
    result = verdict(gate, tmp_path, current, case_list=BASE_CASES)
    assert result.passed is True
    assert result.regressed == []


# --- the PR body -------------------------------------------------------------------------

BODY = """## Summary

The new prompt changes `berlin:9`, which is not accepted here.

## Accepted changes

- `berlin:1` the new prompt reads the cascade differently (checked by hand)
- snh:2.3 because the operator's table is ambiguous

### Tests

- `other:1`
"""


def test_accepted_changes_reads_only_its_heading(gate: ModuleType) -> None:
    assert gate.accepted_changes(BODY) == {"berlin:1", "snh:2.3"}


@pytest.mark.parametrize("body", [None, "", "## Summary\n\n- `berlin:1`\n"])
def test_no_heading_accepts_nothing(gate: ModuleType, body: str | None) -> None:
    assert gate.accepted_changes(body) == set()


def test_pr_body_comes_from_the_event_file(gate: ModuleType, tmp_path: Path) -> None:
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7, "body": BODY}}), encoding="utf-8")
    assert gate.pr_body(event) == BODY


def test_a_push_event_has_no_pr_body(gate: ModuleType, tmp_path: Path) -> None:
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"ref": "refs/heads/main", "after": "abc"}), encoding="utf-8")
    assert gate.pr_body(event) is None
    assert gate.pr_body(None) is None


def test_an_empty_pr_body_accepts_nothing(gate: ModuleType, tmp_path: Path) -> None:
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7, "body": None}}), encoding="utf-8")
    assert not gate.pr_body(event)
    assert gate.accepted_changes(gate.pr_body(event)) == set()
