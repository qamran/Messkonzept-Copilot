"""MKC-439 item 2: the outage test restores the database on an event, not on a timer.

CI run 47234111270 (PR #435) failed `test_an_outage_the_worker_waits_out_leaves_a_row` with
`assert [] == [('database_unavailable', False)]` and the log line "database error
OperationalError (the database is reachable)": the 1-second `threading.Timer` restored the
database before the worker's first `_database_up()` probe, so the worker took the "reachable"
branch and wrote no outage row.

The race test below makes that probe slow (as on a slow runner) and runs the real test. It
fails while the restore is timed and passes once the restore is driven by the worker itself
(its failed probe, or its first wait in `_wait_for_database`).
"""

import inspect
import time

import pytest
from sqlalchemy import Engine
from sqlalchemy.engine import URL

from mkc.worker.executor import Executor
from tests.worker import test_tracing

SLOW_PROBE_SECONDS = 1.5  # longer than the old 1-second timer


def test_the_outage_test_has_no_timer() -> None:
    source = inspect.getsource(test_tracing.test_an_outage_the_worker_waits_out_leaves_a_row)
    assert "Timer(" not in source, "the restore must follow the worker's retry, not a timer"


def test_the_outage_row_survives_a_slow_first_probe(
    engine: Engine, database_env: URL, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = Executor._database_up

    def slow_probe(self: Executor) -> bool:
        time.sleep(SLOW_PROBE_SECONDS)
        return probe(self)

    monkeypatch.setattr(Executor, "_database_up", slow_probe)
    test_tracing.test_an_outage_the_worker_waits_out_leaves_a_row(engine, database_env)
