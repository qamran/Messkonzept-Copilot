"""MKC-436 item 4: PR #167 findings 3 and 6 in the harness (red tests, lane A, wave 12).

- Finding 3: `loop._stop` writes a baseline run's ended items (`RunMemory.write_report`) and
  then calls `stop_run`, which commits without the fence when the run is no longer
  `running`, so a worker that lost its lease writes item end states (decision 57 (2): it
  never writes again). Pinned: when the lease is lost and the run was stopped elsewhere, a
  baseline stop writes no item row (the fence raises before anything is committed).
- Finding 6 (decision 60 (3), decision 145 (2)): baseline counts its run limits in memory
  from the attempt's start, so a baseline run that is claimed again (a worker retry, a
  resume, E4's second process) can spend `max_cost_eur` once per attempt. Pinned: the cost
  of the run's earlier attempts in `run_log` counts against the limit, so an attempt that
  starts with the limit already spent stops the run (`cost_limit`) before any model call.
  Where that is done (`execute_run`, the loop or the limits) is the development agent's.

No model call: `FakeChatModel` behind a real `ModelClient` (`tests.harness.test_loop`).
"""

from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Engine, func, text, update
from sqlalchemy.orm import Session

from mkc.db.models import Run, RunLog
from mkc.harness.faults import FaultInjector, FaultPlan
from mkc.harness.limits import Limits
from mkc.worker.lease import LeaseLost, fence
from tests.harness.conftest import states
from tests.harness.test_baseline import go, make, saved
from tests.models.fakes import FakeChatModel

OWNER = "worker-1"


# --- finding 3: a baseline stop is fenced ---------------------------------------------------


def _lease(engine: Engine, run_id: int, owner: str) -> None:
    with Session(engine) as session, session.begin():
        session.execute(
            update(Run)
            .where(Run.id == run_id)
            .values(lease_owner=owner, lease_expires_at=func.now() + text("interval '5 minutes'"))
        )


class _StoppedElsewhereAfterItem1(FaultInjector):
    """No fault: when item 1 has ended, another process stops the run and takes its lease
    (an API stop and a new claim), so this worker's fence must refuse from now on."""

    def __init__(self, engine: Engine, run_id: int) -> None:
        super().__init__(FaultPlan())
        self.engine, self.run_id = engine, run_id

    def item_ended(self, outcome: Any) -> None:
        with self.engine.begin() as conn:
            conn.execute(text("set local lock_timeout = '5s'"))
            conn.execute(
                text("update run set state = 'stopped', stop_reason = 'cost_limit', "
                     "lease_owner = 'worker-2' where id = :id"),
                {"id": self.run_id},
            )  # fmt: skip


def test_a_baseline_stop_after_the_lease_was_lost_writes_no_item(engine: Engine) -> None:
    """Item 1 saves (one call); the run step limit of 1 is hit before item 2, after the run
    was stopped and leased elsewhere. Today `write_report` writes item 1's end state and
    `stop_run` commits it unfenced, because the run is no longer `running`."""
    run_id, _ = make(engine, 2)
    _lease(engine, run_id, OWNER)
    hook = _StoppedElsewhereAfterItem1(engine, run_id)
    model = FakeChatModel(responses=[saved(1), saved(2)])
    with pytest.raises(LeaseLost):
        go(engine, run_id, model, faults=hook,
           fence=lambda session: fence(session, run_id, owner=OWNER),
           limits=Limits(max_steps_item=6, max_steps_run=1))  # fmt: skip
    assert states(engine, run_id) == ("stopped", ["queued", "queued"])
    assert len(model.seen) == 1, "the fence refused at the stop, before item 2"


def test_guard_a_baseline_stop_with_the_lease_held_writes_the_ended_items(
    engine: Engine,
) -> None:
    """Green today: with the lease held, the same stop writes item 1's end state."""
    run_id, _ = make(engine, 2)
    _lease(engine, run_id, OWNER)
    model = FakeChatModel(responses=[saved(1), saved(2)])
    go(engine, run_id, model, fence=lambda session: fence(session, run_id, owner=OWNER),
       limits=Limits(max_steps_item=6, max_steps_run=1))  # fmt: skip
    assert states(engine, run_id) == ("stopped", ["pending_approval", "queued"])


# --- finding 6: a baseline run's cost limit holds across attempts ---------------------------


def _earlier_attempt(engine: Engine, run_id: int, *costs: str) -> None:
    """The `run_log` model rows an earlier, interrupted attempt of the run left behind."""
    with Session(engine) as session, session.begin():
        session.add_all(
            RunLog(run_id=run_id, item_id=None, step=n, kind="model", name="fake-model",
                   ok=True, mode="live", cost_eur=Decimal(cost))
            for n, cost in enumerate(costs, start=1)
        )  # fmt: skip


def test_a_baseline_attempt_that_starts_over_the_cost_limit_stops_before_any_call(
    engine: Engine,
) -> None:
    """Two earlier calls cost 0.0006 EUR; the limit is 0.0005. Today the new attempt counts
    from 0 and runs both items."""
    run_id, _ = make(engine, 2)
    _earlier_attempt(engine, run_id, "0.0003", "0.0003")
    model = FakeChatModel(responses=[saved(1), saved(2)])
    go(engine, run_id, model, limits=Limits(max_steps_item=6, max_cost_eur=Decimal("0.0005")))
    assert model.seen == [], "the limit was spent by the earlier attempt"
    with Session(engine) as session:
        run = session.get_one(Run, run_id)
        assert (run.state, run.stop_reason) == ("stopped", "cost_limit")
    assert states(engine, run_id) == ("stopped", ["queued", "queued"])


def test_a_baseline_attempt_stops_when_its_own_calls_reach_what_is_left(
    engine: Engine,
) -> None:
    """One earlier call cost 0.0003 EUR; the limit is 0.0005: the new attempt's first call
    (0.0003) reaches it, so item 2 never starts. Today the attempt has 0.0005 of its own."""
    run_id, _ = make(engine, 2)
    _earlier_attempt(engine, run_id, "0.0003")
    model = FakeChatModel(responses=[saved(1), saved(2)])
    go(engine, run_id, model, limits=Limits(max_steps_item=6, max_cost_eur=Decimal("0.0005")))
    assert len(model.seen) == 1
    with Session(engine) as session:
        assert session.get_one(Run, run_id).stop_reason == "cost_limit"


def test_guard_a_baseline_attempt_under_the_limit_runs_as_before(engine: Engine) -> None:
    """Green today: earlier cost well under the limit changes nothing."""
    run_id, _ = make(engine, 2)
    _earlier_attempt(engine, run_id, "0.0003")
    model = FakeChatModel(responses=[saved(1), saved(2)])
    go(engine, run_id, model, limits=Limits(max_steps_item=6, max_cost_eur=Decimal("0.01")))
    assert len(model.seen) == 2
    assert states(engine, run_id) == ("awaiting_approval", ["pending_approval"] * 2)
