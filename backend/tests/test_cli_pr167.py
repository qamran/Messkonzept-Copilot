"""MKC-436 item 4: PR #167 findings 4 and the rest of 5 in the `mkc run` CLI (red tests,
lane A, wave 12).

- Finding 4: exit 0 must mean the run ended well. An inline run that ends `stopped`, or that
  is left `running` after an error the executor caught, exits with a code of its own: not
  0 (done), 1 (refused), 2 (bad input) or 137 (killed by a fault plan). The numbers are the
  development agent's (module docstring of `mkc.cli` and the runbook); the printed state
  stays. `awaiting_approval` and `done` stay 0 (`tests/test_cli.py`).
- Finding 5, the rest: `--faults`/`--plan` without `--inline` is refused with exit 2 before
  anything changes (the worker never injects, so the plan would be ignored silently), on
  `start` (no run is created) and on `resume` (the run stays as it was). Ctrl-C during an
  inline run releases the lease (today it is left to expire) and the exit is not 0.

No model call: the scripted fake of `tests/test_cli.py`.
"""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from mkc.db.models import Run
from tests.harness.conftest import engine, make_run
from tests.harness.test_baseline import saved
from tests.helpers.cli import strip_ansi
from tests.models.fakes import FakeChatModel
from tests.test_cli import E4_FILE, items, mkc, model, run_row

__all__ = ["engine", "items", "model"]

OWN_CODES = (0, 1, 2, 137)
"""The codes that already mean something else (`mkc.cli`'s docstring)."""


def _runs(engine: Engine) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(Run)) or 0


# --- finding 4: the exit code says how the run ended ----------------------------------------


def test_an_inline_run_that_ends_stopped_does_not_exit_0(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MKC_RUN_MAX_COST_EUR", "0.0002")  # one turn costs 0.0003
    model.responses = [saved(1), saved(2)]
    result = mkc("run", "start", "--items", str(items), "--inline")
    assert result.exception is None or isinstance(result.exception, SystemExit), result.output
    assert "stopped (cost_limit)" in result.output
    assert run_row(engine, 1).lease_owner is None
    assert result.exit_code not in OWN_CODES, result.exit_code


class _CaughtError:
    """An executor whose run ended in an error it caught and logged (lease lost, database
    error, unexpected error): `run_once` claimed the run and returns, the run stays
    `running`."""

    owner = "cli-test"

    def __enter__(self) -> "_CaughtError":
        return self

    def __exit__(self, *exc: Any) -> None:
        return None

    def run_once(self, run_id: int | None = None) -> bool:
        return True


def test_an_inline_run_left_running_does_not_exit_0(
    engine: Engine, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mkc.cli.build_executor", lambda *args, **kwargs: _CaughtError())
    run_id, _ = make_run(engine, "queued")
    result = mkc("run", "resume", str(run_id), "--inline")
    assert result.exception is None or isinstance(result.exception, SystemExit), result.output
    assert "running" in result.output
    assert result.exit_code not in OWN_CODES, result.exit_code


# --- finding 5, the rest: faults only inline; Ctrl-C releases the lease ---------------------


def test_start_with_faults_but_not_inline_exits_2_and_creates_no_run(
    engine: Engine, items: Path
) -> None:
    args = ("--faults", str(E4_FILE), "--plan", "kill_at_turn")
    result = mkc("run", "start", "--items", str(items), *args)
    assert result.exit_code == 2, result.output
    assert "--inline" in strip_ansi(result.output)
    assert _runs(engine) == 0


def test_resume_with_faults_but_not_inline_exits_2_and_leaves_the_run(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    args = ("--faults", str(E4_FILE), "--plan", "kill_at_turn")
    result = mkc("run", "resume", str(run_id), *args)
    assert result.exit_code == 2, result.output
    assert "--inline" in strip_ansi(result.output)
    assert run_row(engine, run_id).state == "stopped"


def test_ctrl_c_during_an_inline_run_releases_the_lease(
    engine: Engine, items: Path, model: FakeChatModel
) -> None:
    model.error = KeyboardInterrupt()  # type: ignore[assignment]  # the user presses Ctrl-C
    result = mkc("run", "start", "--items", str(items), "--inline")
    assert len(model.seen) == 1
    assert run_row(engine, 1).lease_owner is None, "released, so resume can go on at once"
    assert result.exit_code != 0
