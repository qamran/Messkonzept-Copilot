"""MKC-436 item 4, findings 4 and 5: the development agent's tests (lane A, wave 12;
coordinator rulings 9 and 12, decision 172).

- Ctrl-C in an inline run exits 130 (not 1, which means "refused"), and says how to resume.
- `mkc run start --inline` creates the run already leased to the CLI's own owner, so no
  worker can take it (without the fault plan) between the create and the claim; the claim
  takes its own lease. A failure before the claim releases that lease. Without `--inline`
  the run is created free, for the worker.
- `waiting_for_database` after an inline run counts as left running (exit 4).

No model call: the scripted fake of `tests/test_cli.py`.
"""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, update
from sqlalchemy.orm import Session

from mkc.db.models import Run
from tests.harness.conftest import engine, make_run
from tests.test_cli import items, mkc, model, run_row

__all__ = ["engine", "items", "model"]


def test_ctrl_c_exits_130_and_says_how_to_resume(
    engine: Engine, items: Path, model: Any
) -> None:
    model.error = KeyboardInterrupt()
    result = mkc("run", "start", "--items", str(items), "--inline")
    assert result.exit_code == 130, result.output
    assert "mkc run resume 1" in result.output
    assert run_row(engine, 1).lease_owner is None


class _Recorder:
    """An executor stub: notes who held the run's lease when it was built, claims nothing
    new and leaves the run as it is."""

    seen: list[tuple[str | None, str]] = []

    def __init__(self, engine: Engine, owner: str) -> None:
        self.owner = owner
        with Session(engine) as session:
            run = session.get_one(Run, 1)
            _Recorder.seen.append((run.lease_owner, owner))

    def __enter__(self) -> "_Recorder":
        return self

    def __exit__(self, *exc: Any) -> None:
        return None

    def run_once(self, run_id: int | None = None) -> bool:
        return True


def test_an_inline_start_creates_the_run_leased_to_the_cli(
    engine: Engine, items: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _Recorder.seen = []
    monkeypatch.setattr(
        "mkc.cli.build_executor", lambda *a, **kw: _Recorder(engine, kw["owner"])
    )
    result = mkc("run", "start", "--items", str(items), "--inline")
    ((held, owner),) = _Recorder.seen
    assert owner.startswith("cli-") and held == owner, "leased to the CLI from the create on"
    assert result.exit_code == 4, result.output  # the stub left it running
    assert run_row(engine, 1).lease_owner is None, "released after the inline run"


def test_a_failure_before_the_claim_releases_the_lease(
    engine: Engine, items: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_a: Any, **_kw: Any) -> Any:
        raise RuntimeError("no executor")

    monkeypatch.setattr("mkc.cli.build_executor", broken)
    result = mkc("run", "start", "--items", str(items), "--inline")
    assert isinstance(result.exception, RuntimeError)
    assert run_row(engine, 1).lease_owner is None


def test_a_start_without_inline_leaves_the_run_free(engine: Engine, items: Path) -> None:
    assert mkc("run", "start", "--items", str(items)).exit_code == 0
    run = run_row(engine, 1)
    assert (run.lease_owner, run.lease_expires_at) == (None, None)


def test_waiting_for_database_after_an_inline_run_exits_4(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_id, _ = make_run(engine, "queued")

    class _Waits(_Recorder):
        def __init__(self) -> None:
            self.owner = "cli-x"

        def run_once(self, run_id: int | None = None) -> bool:
            with Session(engine) as session, session.begin():
                session.execute(update(Run).values(state="waiting_for_database"))
            return True

    monkeypatch.setattr("mkc.cli.build_executor", lambda *a, **kw: _Waits())
    result = mkc("run", "resume", str(run_id), "--inline")
    assert result.exit_code == 4, result.output
    assert "waiting_for_database" in result.output
