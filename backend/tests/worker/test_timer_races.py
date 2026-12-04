"""MKC-448: the worker tests drive their steps from the worker's own calls, not from timers.

MKC-402's full gate at `2bb8d5c` failed `test_worker_refreshes_heartbeat_on_every_poll` once
with `assert aged.is_set()`: a `threading.Timer(0.2, ...)` aged the heartbeat file, which a
slow start had not written yet, so the timer thread raised and nothing was aged. MKC-439 fixed
the same race in the outage tests (`Outage.restore_on_wait`).

Each test below slows one step of the worker (as a busy runner does) and runs the real test:
- the heartbeat test, with a slow first heartbeat write;
- the SIGTERM test, with a slow `build_executor`, so the old 0.2-second timer raised SIGTERM
  before `run()` installed its handler (here a recording handler stands in for pytest's
  default, which would end the test process);
- the shutdown-during-an-outage test, with a slow start, so the old 0.5-second timer stopped
  the worker before its first wait and the test passed without testing the wait.
"""

import signal
import time
from pathlib import Path
from types import FrameType

import pytest

from mkc.worker import main
from mkc.worker.executor import Executor
from tests.worker import test_heartbeat, test_outage, test_worker

SLOW_SECONDS = 1.0  # longer than the old 0.2- and 0.5-second timers


def test_the_heartbeat_survives_a_slow_first_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    touch = Executor._touch
    calls = 0

    def slow_first_touch(self: Executor) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            time.sleep(SLOW_SECONDS)
        touch(self)

    monkeypatch.setattr(Executor, "_touch", slow_first_touch)
    test_heartbeat.test_worker_refreshes_heartbeat_on_every_poll(tmp_path, monkeypatch)


def test_sigterm_survives_a_slow_start(monkeypatch: pytest.MonkeyPatch) -> None:
    build = main.build_executor
    early: list[int] = []

    def slow_build(*args: object, **kwargs: object) -> Executor:
        time.sleep(SLOW_SECONDS)
        return build(*args, **kwargs)  # type: ignore[arg-type]

    def record(signum: int, _frame: FrameType | None) -> None:  # a SIGTERM before run()'s own
        early.append(signum)

    monkeypatch.setattr(main, "build_executor", slow_build)
    previous = signal.signal(signal.SIGTERM, record)
    try:
        test_worker.test_run_stops_on_sigterm(monkeypatch)
    finally:
        signal.signal(signal.SIGTERM, previous)
    assert early == [], "SIGTERM came before run() installed its handler"


def test_the_shutdown_reaches_the_wait_after_a_slow_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enter = Executor.__enter__
    waited: list[float] = []
    wait_for_database = Executor._wait_for_database

    def slow_enter(self: Executor) -> Executor:
        time.sleep(SLOW_SECONDS)
        return enter(self)

    def spy(self: Executor) -> bool:
        waited.append(time.monotonic())
        return wait_for_database(self)

    monkeypatch.setattr(Executor, "__enter__", slow_enter)
    monkeypatch.setattr(Executor, "_wait_for_database", spy)
    test_outage.test_shutdown_ends_the_wait_for_an_unreachable_database()
    assert waited, "the worker stopped before it waited for the database"
