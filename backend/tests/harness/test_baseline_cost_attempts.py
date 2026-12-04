"""MKC-436 item 4, finding 6: the development agent's tests (lane A, wave 12; coordinator
ruling 7, decision 172).

- Only the earlier attempts' billed model rows count (`live` and `record`, coordinator
  answer 14): a `replay` row's recorded cost was never paid in this run.
- Without a `run_log` tracer among `tool_tracers` (the worker, the CLI and E4 always wire
  one), the attempt's own calls are not logged, so a later attempt can't count them: a
  warning says so. With one wired there is no warning.
- The stop's trace event carries the cost with the earlier attempts' part.
- A full run is unchanged: it counts its stored turns, never `run_log`.

No model call: `FakeChatModel` behind a real `ModelClient`.
"""

import logging
from decimal import Decimal

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Run, RunLog
from mkc.harness.limits import Limits, StopEvent
from mkc.observability.trace import Tracer
from tests.harness.test_baseline import go, make, saved
from tests.models.fakes import FakeChatModel

LIMIT = Limits(max_steps_item=6, max_cost_eur=Decimal("0.0005"))


def _earlier(engine: Engine, run_id: int, mode: str, cost: str) -> None:
    with Session(engine) as session, session.begin():
        session.add(RunLog(run_id=run_id, item_id=None, step=1, kind="model", name="m",
                           ok=True, mode=mode, cost_eur=Decimal(cost)))  # fmt: skip


def _stop_reason(engine: Engine, run_id: int) -> str | None:
    with Session(engine) as session:
        return session.get_one(Run, run_id).stop_reason


def test_replay_rows_of_earlier_attempts_do_not_count(engine: Engine) -> None:
    run_id, _ = make(engine, 2)
    _earlier(engine, run_id, "replay", "0.0006")
    model = FakeChatModel(responses=[saved(1), saved(2)])
    go(engine, run_id, model, limits=LIMIT)
    assert len(model.seen) == 2 and _stop_reason(engine, run_id) is None


def test_no_run_log_tracer_is_warned_about(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    run_id, _ = make(engine, 1)
    with caplog.at_level(logging.WARNING, logger="mkc.harness.runner"):
        go(engine, run_id, FakeChatModel(responses=[saved(1)]))
    (record,) = [r for r in caplog.records if r.name == "mkc.harness.runner"]
    assert f"run {run_id}" in record.getMessage() and "run_log" in record.getMessage()


def test_a_wired_run_log_tracer_is_not_warned_about(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    run_id, _ = make(engine, 1)
    tracer = Tracer(sessionmaker(bind=engine))
    with caplog.at_level(logging.WARNING, logger="mkc.harness.runner"):
        go(engine, run_id, FakeChatModel(responses=[saved(1)]), tool_tracers=(tracer.span_tool,))
    assert [r for r in caplog.records if r.name == "mkc.harness.runner"] == []


def test_the_stop_event_carries_the_earlier_cost(engine: Engine) -> None:
    run_id, _ = make(engine, 2)
    _earlier(engine, run_id, "live", "0.0006")
    events: list[StopEvent] = []
    go(engine, run_id, FakeChatModel(responses=[saved(1)]), limits=LIMIT, tracers=[events.append])
    (event,) = events
    assert (event.reason.value, event.cost_eur) == ("cost_limit", Decimal("0.0006"))


def test_a_full_run_ignores_run_log_cost(engine: Engine, caplog: pytest.LogCaptureFixture) -> None:
    run_id, _ = make(engine, 1, mode="full")
    _earlier(engine, run_id, "live", "0.0006")
    model = FakeChatModel(responses=[saved(1)])
    with caplog.at_level(logging.WARNING, logger="mkc.harness.runner"):
        go(engine, run_id, model, limits=LIMIT)
    assert len(model.seen) == 1 and _stop_reason(engine, run_id) is None
    assert [r for r in caplog.records if r.name == "mkc.harness.runner"] == []


def test_record_rows_of_earlier_attempts_count(engine: Engine) -> None:
    """Coordinator answer 14: a `record`-mode call is billed too, so it counts."""
    run_id, _ = make(engine, 2)
    _earlier(engine, run_id, "record", "0.0006")
    model = FakeChatModel(responses=[saved(1), saved(2)])
    go(engine, run_id, model, limits=LIMIT)
    assert model.seen == [] and _stop_reason(engine, run_id) == "cost_limit"
