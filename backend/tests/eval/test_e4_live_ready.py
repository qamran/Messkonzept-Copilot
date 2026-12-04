"""MKC-436 items 1 and 2 (E4 ready for the live run): red tests (lane A, wave 12).

- Item 1 (PR #430 note 3): a full-mode arm logs its `enqueue_approval` rows. Today the trace
  path guarantees it, and a later change that stopped tracing run-scope calls would make
  full's `repeated_enqueues` 0 silently. Pinned: each arm reports `enqueues`, the ok
  `enqueue_approval` rows of its run in `run_log` (beside `saves`); in full mode it is one
  per item in every plan. The guard below reads `run_log` directly (green today); the red
  part is the new field.
- Item 2 (PR #430 note 4): an error other than `InjectedKill` (or another `BaseException`)
  in `execute_run` no longer ends the whole E4 run with no report. Pinned: `run_e4` returns;
  the arms finished before it are kept as they were; the failed arm is named in
  `report["failed"]` (a list of `{"arm": "<plan>:<mode>", "error": "<type>: <message>"}`),
  has a case with `passed` False and a note; its run's lease is released; `write_e4` writes
  the report; `mkc eval e4` exits 1 after writing it, naming the arm, whichever mode failed.
  Whether the arms after the failed one still run is left to the development agent.

No model call: the scripted fake of `test_e4_runner`.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.db.models import Run, RunLog
from mkc.harness.faults import FaultPlan
from mkc.harness.runner import execute_run as real_execute_run
from tests.eval.test_e4_runner import MODES, N_ITEMS, items, make_client_factory, run

PLANS = {"no_faults": FaultPlan(), "rate_limit": FaultPlan(rate_limit_at=2)}


def _enqueue_rows(engine: Engine, run_id: int) -> int:
    with Session(engine) as session:
        return session.scalar(
            select(func.count(RunLog.id)).where(
                RunLog.run_id == run_id,
                RunLog.kind == "tool",
                RunLog.name == "enqueue_approval",
                RunLog.ok.is_(True),
            )
        ) or 0  # fmt: skip


# --- item 1: the enqueue rows of a full arm -------------------------------------------------


def test_guard_a_full_arm_logs_one_enqueue_row_per_item(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Green today: every full arm's run has one ok `enqueue_approval` row per item; a
    baseline arm's has one per item plus its repeated ones."""
    report = run(sessions)
    for plan, modes in report["arms"].items():
        assert _enqueue_rows(engine, modes["full"]["run_id"]) == N_ITEMS, plan
        base = modes["baseline"]
        assert _enqueue_rows(engine, base["run_id"]) == N_ITEMS + base["repeated_enqueues"], plan


def test_each_arm_reports_its_enqueues_one_per_item_in_full(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Red: `enqueues` is the arm's ok `enqueue_approval` rows in `run_log`, both modes; a
    full arm has exactly one per item, so a tracing change can't make it 0 unnoticed."""
    report = run(sessions)
    for plan, modes in report["arms"].items():
        for mode in MODES:
            arm = modes[mode]
            assert "enqueues" in arm, f"{plan}:{mode} has no `enqueues`"
            assert arm["enqueues"] == _enqueue_rows(engine, arm["run_id"]), f"{plan}:{mode}"
        assert modes["full"]["enqueues"] == N_ITEMS, plan
        base = modes["baseline"]
        assert base["enqueues"] == N_ITEMS + base["repeated_enqueues"], plan


# --- item 2: an unexpected error in one arm -------------------------------------------------


class _Boom(RuntimeError):
    pass


def _failing_on(call: int, monkeypatch: pytest.MonkeyPatch, error: BaseException) -> list[int]:
    """`execute_run` as E4 calls it, raising `error` on its `call`-th call (1-based)."""
    calls: list[int] = []

    def wrapped(*args: Any, **kwargs: Any) -> Any:
        calls.append(len(calls) + 1)
        if len(calls) == call:
            raise error
        return real_execute_run(*args, **kwargs)

    monkeypatch.setattr("mkc.eval.e4.execute_run", wrapped)
    return calls


def _leased(engine: Engine) -> list[int]:
    with Session(engine) as session:
        return list(session.scalars(select(Run.id).where(Run.lease_owner.is_not(None))))


def test_an_unexpected_error_keeps_the_finished_arms_and_names_the_failed_one(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fourth `execute_run` call is `rate_limit:baseline` (the no-fault arm runs first,
    full before baseline)."""
    _failing_on(4, monkeypatch, _Boom("database gone"))
    report = run(sessions, plans=PLANS)  # returns: no exception ends the E4 run

    for plan, mode in (("no_faults", "full"), ("no_faults", "baseline"), ("rate_limit", "full")):
        arm = report["arms"][plan][mode]
        assert (arm["completed"], arm["completion_rate"]) == (N_ITEMS, 1.0), f"{plan}:{mode}"
    assert report["overhead"]["steps"] == 0, "both no-fault arms finished: the overhead stays"

    assert [f["arm"] for f in report["failed"]] == ["rate_limit:baseline"]
    (failed,) = report["failed"]
    assert "_Boom" in failed["error"] and "database gone" in failed["error"]
    cases = {c["key"]: c["passed"] for c in report["cases"]}
    assert cases["rate_limit:baseline"] is False
    assert cases["no_faults:full"] is True and cases["rate_limit:full"] is True
    assert any("rate_limit:baseline" in note for note in report["notes"])
    assert _leased(engine) == [], "the failed arm's run is not left leased"


def test_a_failed_no_fault_arm_leaves_no_overhead_and_the_report_is_written(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:  # fmt: skip
    _failing_on(1, monkeypatch, _Boom("first arm"))
    report = run(sessions, plans={"no_faults": FaultPlan()})
    assert [f["arm"] for f in report["failed"]] == ["no_faults:full"]
    assert report["overhead"] == {"time_s": None, "cost_eur": None, "steps": None}
    from mkc.eval.e4 import write_e4

    json_path, *_ = write_e4(report, tmp_path, now=datetime(2026, 12, 4, 9, 0))
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert [f["arm"] for f in data["failed"]] == ["no_faults:full"]


def test_guard_an_interrupt_still_ends_the_e4_run(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Green today: Ctrl-C is not an arm failure; it ends the run, and the lease is
    released."""
    _failing_on(2, monkeypatch, KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        run(sessions, plans={"no_faults": FaultPlan()})
    assert _leased(engine) == []


def test_the_cli_exits_1_after_writing_the_report_when_an_arm_failed(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed baseline arm is exit 1 too (today only a failed full case is)."""
    _, make_client = make_client_factory()
    monkeypatch.setattr("mkc.cli.make_client", lambda settings, tracers: make_client(tracers))
    monkeypatch.setenv("MKC_MODEL_BACKOFF_BASE_SECONDS", "0.001")
    monkeypatch.setenv("MKC_MODEL_BACKOFF_MAX_SECONDS", "0.001")
    _failing_on(4, monkeypatch, _Boom("database gone"))
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump([s.model_dump() for s in items()]), encoding="utf-8")
    out = tmp_path / "reports"
    result = CliRunner().invoke(
        app, ["eval", "e4", "--items", str(path), "--plan", "rate_limit", "--out", str(out)]
    )
    assert not isinstance(result.exception, _Boom), "the error ended the command"
    assert result.exit_code == 1, result.output
    assert "rate_limit:baseline" in result.output
    (json_path,) = out.glob("*-e4.json")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert [f["arm"] for f in data["failed"]] == ["rate_limit:baseline"]
