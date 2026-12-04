"""MKC-457 item 1: `mkc run resume --inline` resumes and leases in one transaction (red tests,
lane A, wave 12; PR #456 review note 1, coordinator ruling 2).

Today `resume` moves `stopped -> running` in one transaction and `_process` claims the lease
in a second one, so a live worker can take the run in between: the CLI then exits 1 and the
fault plan is never applied. Pinned (as `mkc run start --inline` does since decision 172):

- (a) a `stopped` run is resumed and leased to this process in one commit: a worker that
  tries to claim it before the executor runs gets nothing, the run is processed here, and a
  fault plan is applied (exit 137);
- (b) a `running` or `waiting_for_database` run whose lease another owner holds and has not
  expired is refused: exit 1, a message naming the holder, the row unchanged, and no
  executor built (so no fault plan armed);
- (c) a `running` run with no lease or an expired one is leased to this process in the same
  transaction and processed;
- (d) without `--inline` nothing is leased (unchanged).

The seam is `mkc.cli.build_executor` (wrapped, the real one still runs): it is built after
the resume's commit and before the executor claims the run, so a worker's claim made there
is a claim in the race window. Which function takes the lease (`resume_run` may) is free.

No model call: the scripted fake of `tests/test_cli.py`.
"""

from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, event, func, select, text, update
from sqlalchemy.orm import Session

from mkc import cli as mkc_cli
from mkc.db.models import Run
from mkc.worker.lease import claim_run
from tests.harness.conftest import engine, make_run
from tests.harness.test_baseline import READ, saved
from tests.models.fakes import FakeChatModel
from tests.test_cli import E4_FILE, items, mkc, model, run_row

__all__ = ["engine", "items", "model"]

WORKER = "worker-1"


class _Window:
    """Wraps the real `build_executor`. With `worker_claims`, a live worker tries to claim
    the run first (in its own committed transaction), as it could between two commits."""

    def __init__(self, engine: Engine, run_id: int, *, worker_claims: bool) -> None:
        self.engine, self.run_id, self.worker_claims = engine, run_id, worker_claims
        self.calls = 0
        self.owner: str | None = None
        self.worker_got: bool | None = None
        self.lease_seen: tuple[str | None, bool] | None = None
        self.real = mkc_cli.build_executor

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        self.owner = kwargs.get("owner")
        with Session(self.engine) as session:
            owner, live = session.execute(
                select(Run.lease_owner, Run.lease_expires_at > func.now()).where(
                    Run.id == self.run_id
                )
            ).one()
            self.lease_seen = (owner, bool(live))
        if self.worker_claims:
            with Session(self.engine) as session, session.begin():
                got = claim_run(session, owner=WORKER, lease_seconds=60, run_id=self.run_id)
                self.worker_got = got is not None
        return self.real(*args, **kwargs)


def _created(items: Path) -> int:
    result = mkc("run", "start", "--items", str(items))
    assert result.exit_code == 0, result.output
    return 1


def _set(engine: Engine, run_id: int, **values: Any) -> None:
    with Session(engine) as session, session.begin():
        session.execute(update(Run).where(Run.id == run_id).values(**values))


def _lease(engine: Engine, run_id: int, owner: str, interval: str) -> None:
    _set(engine, run_id, lease_owner=owner,
         lease_expires_at=func.now() + text(f"interval '{interval}'"))  # fmt: skip


def _row(engine: Engine, run_id: int) -> tuple[str, str | None, str | None, datetime | None]:
    run = run_row(engine, run_id)
    return run.state, run.stop_reason, run.lease_owner, run.lease_expires_at


# --- (a) a stopped run: resumed and leased in one commit ------------------------------------


def test_a_stopped_run_is_leased_before_a_worker_can_claim_it(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_id = _created(items)
    _set(engine, run_id, state="stopped", stop_reason="wall_time")
    window = _Window(engine, run_id, worker_claims=True)
    monkeypatch.setattr("mkc.cli.build_executor", window)
    model.responses = [READ, saved(1), saved(2)]
    result = mkc("run", "resume", str(run_id), "--inline")
    assert window.calls == 1, result.output
    assert window.lease_seen == (window.owner, True), "not leased to this process at once"
    assert window.worker_got is False, "a worker took the run between resume and claim"
    assert result.exit_code == 0, result.output
    assert "awaiting_approval" in result.output
    assert run_row(engine, run_id).lease_owner is None  # released at the end, as before


def test_a_stopped_run_with_a_fault_plan_gets_the_fault_not_a_worker(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_id = _created(items)
    _set(engine, run_id, state="stopped", stop_reason="wall_time")
    window = _Window(engine, run_id, worker_claims=True)
    monkeypatch.setattr("mkc.cli.build_executor", window)
    model.responses = [saved(1), saved(2)]
    args = ("--faults", str(E4_FILE), "--plan", "kill_during_approval")
    result = mkc("run", "resume", str(run_id), "--inline", *args)
    assert window.worker_got is False
    assert result.exit_code == 137, result.output  # the fault plan ran, not exit 1
    assert run_row(engine, run_id).lease_owner is None  # released, so resume can go on


def test_no_commit_shows_the_resumed_run_unleased(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One commit, not two: every commit before the executor is built leaves the run either
    still `stopped` or `running` with a live lease (a second claim transaction would show a
    committed `running` run with no lease in between)."""
    run_id = _created(items)
    _set(engine, run_id, state="stopped", stop_reason="wall_time")
    window = _Window(engine, run_id, worker_claims=False)
    monkeypatch.setattr("mkc.cli.build_executor", window)
    seen: list[tuple[str, str | None, bool]] = []

    def committed(session: Session) -> None:
        if window.calls == 0:
            with engine.connect() as conn:
                state, owner, live = conn.execute(
                    select(Run.state, Run.lease_owner, Run.lease_expires_at > func.now()).where(
                        Run.id == run_id
                    )
                ).one()
                seen.append((state, owner, bool(live)))

    event.listen(Session, "after_commit", committed)
    try:
        model.responses = [READ, saved(1), saved(2)]
        result = mkc("run", "resume", str(run_id), "--inline")
    finally:
        event.remove(Session, "after_commit", committed)
    assert window.calls == 1, result.output
    assert seen, "no commit seen before the executor was built"
    assert [s for s in seen if s[0] != "stopped" and not s[2]] == [], seen


# --- (b) a live lease of another owner: refused before anything is armed ------------------


@pytest.mark.parametrize("state", ["running", "waiting_for_database"])
def test_a_run_leased_by_another_owner_is_refused_and_left_alone(
    engine: Engine, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    run_id, _ = make_run(engine, "queued", run_state=state)
    _lease(engine, run_id, WORKER, "5 minutes")
    before = _row(engine, run_id)
    window = _Window(engine, run_id, worker_claims=False)
    monkeypatch.setattr("mkc.cli.build_executor", window)
    args = ("--faults", str(E4_FILE), "--plan", "kill_at_turn")
    result = mkc("run", "resume", str(run_id), "--inline", *args)
    assert result.exit_code == 1, result.output
    assert WORKER in result.output, "the message names the lease's holder"
    assert window.calls == 0, "refused before an executor (and its fault plan) was built"
    assert _row(engine, run_id) == before
    assert model.seen == []


# --- (c) no lease or an expired one: leased here in the same transaction --------------------


@pytest.mark.parametrize("lease", ["none", "expired"])
def test_a_running_run_with_a_free_lease_is_leased_here_and_processed(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch,
    lease: str,
) -> None:  # fmt: skip
    run_id = _created(items)
    if lease == "expired":
        _lease(engine, run_id, WORKER, "-1 minutes")
    window = _Window(engine, run_id, worker_claims=True)
    monkeypatch.setattr("mkc.cli.build_executor", window)
    model.responses = [READ, saved(1), saved(2)]
    result = mkc("run", "resume", str(run_id), "--inline")
    assert window.lease_seen == (window.owner, True), "not leased to this process at once"
    assert window.worker_got is False
    assert result.exit_code == 0, result.output
    assert "awaiting_approval" in result.output


# --- (d) without --inline: no lease (guards, green today) -----------------------------------


def test_guard_resume_without_inline_leases_nothing(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    result = mkc("run", "resume", str(run_id))
    assert result.exit_code == 0, result.output
    assert _row(engine, run_id) == ("running", None, None, None)


def test_guard_resume_without_inline_leaves_another_owners_lease(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued")
    _lease(engine, run_id, WORKER, "5 minutes")
    before = _row(engine, run_id)
    result = mkc("run", "resume", str(run_id))
    assert result.exit_code == 0, result.output
    assert _row(engine, run_id) == before
