"""MKC-457 item 1, the development agent's tests (lane A, wave 12; coordinator answer 13,
decision 174).

- A `waiting_for_database` run with no lease or an expired one is leased to this process in
  the resume's transaction, as a `running` one (ruling 2 (c), answer 13), and processed.
- A `stopped` run whose lease another owner still holds is refused like case (b): exit 1,
  the holder named, the run still `stopped`, no executor built.
- `resume_run` without `lease_owner` (the API's call) leases nothing, also on a free lease.
"""

from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from mkc.db.models import Run
from mkc.harness.start import LeasedElsewhere, resume_run
from tests.harness.conftest import engine, make_run
from tests.harness.test_baseline import READ, saved
from tests.models.fakes import FakeChatModel
from tests.test_cli import items, mkc, model, run_row
from tests.test_cli_resume_lease import WORKER, _created, _lease, _row, _set, _Window

__all__ = ["engine", "items", "model"]


@pytest.mark.parametrize("lease", ["none", "expired"])
def test_a_waiting_run_with_a_free_lease_is_leased_here_and_processed(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch,
    lease: str,
) -> None:  # fmt: skip
    run_id = _created(items)
    _set(engine, run_id, state="waiting_for_database")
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
    assert run_row(engine, run_id).lease_owner is None


def test_a_stopped_run_leased_by_another_owner_is_refused_and_stays_stopped(
    engine: Engine, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    _set(engine, run_id, stop_reason="wall_time")
    _lease(engine, run_id, WORKER, "5 minutes")
    before = _row(engine, run_id)
    window = _Window(engine, run_id, worker_claims=False)
    monkeypatch.setattr("mkc.cli.build_executor", window)
    result = mkc("run", "resume", str(run_id), "--inline")
    assert result.exit_code == 1, result.output
    assert WORKER in result.output and "leased" in result.output
    assert window.calls == 0
    assert _row(engine, run_id) == before
    assert model.seen == []


def test_resume_run_raises_leased_elsewhere_and_the_caller_rolls_back(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    _lease(engine, run_id, WORKER, "5 minutes")
    with pytest.raises(LeasedElsewhere) as caught, Session(engine) as session, session.begin():
        resume_run(session, run_id, lease_owner="cli-me", lease_seconds=60)
    assert caught.value.holder == WORKER
    assert _row(engine, run_id)[0] == "stopped"


def test_resume_run_without_a_lease_owner_leases_nothing(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    with Session(engine) as session, session.begin():
        assert resume_run(session, run_id) == ("stopped", None)
    assert _row(engine, run_id) == ("running", None, None, None)


def test_resume_run_with_a_lease_owner_leases_it_for_the_given_seconds(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    with Session(engine) as session, session.begin():
        resume_run(session, run_id, lease_owner="cli-me", lease_seconds=60)
    with Session(engine) as session:
        state, owner, left = session.execute(
            select(Run.state, Run.lease_owner, Run.lease_expires_at - func.now()).where(
                Run.id == run_id
            )
        ).one()
    assert (state, owner) == ("running", "cli-me")
    assert 30 < left.total_seconds() <= 60
