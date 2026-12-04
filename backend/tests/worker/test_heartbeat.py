"""MKC-9.1: the worker writes a heartbeat file; `mkc-worker-health` checks it.

The worker pod has no HTTP port, so its Kubernetes probe runs `mkc-worker-health`.
"""

import os
import threading
import time
from pathlib import Path

import pytest

from mkc.worker import health
from mkc.worker.executor import Executor
from mkc.worker.main import run

OLD = 1_000_000_000.0  # 2001: far older than any max age
TIMEOUT = 10.0  # a refused connect can take 2 s on Windows, twice


def _run_briefly(seconds: float) -> None:
    """Run the worker for about `seconds`. No race: `run()` always enters the executor, whose
    heartbeat thread writes once before `__exit__` can end it, so the file exists (or not)
    however late the stop comes (MKC-448)."""
    stop = threading.Event()
    stopper = threading.Timer(seconds, stop.set)
    stopper.start()
    try:
        run(stop)
    finally:
        stopper.cancel()


def test_worker_writes_heartbeat_on_start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    beat = tmp_path / "heartbeat"
    monkeypatch.setenv("MKC_WORKER_HEARTBEAT_FILE", str(beat))
    monkeypatch.setenv("MKC_WORKER_POLL_SECONDS", "0.05")
    before = time.time()

    _run_briefly(0.2)

    assert beat.is_file()
    assert beat.stat().st_mtime >= before - 1


def test_worker_refreshes_heartbeat_on_every_poll(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The heartbeat thread's own writes drive the test (MKC-448): after its first write the
    file is aged, and the worker stops after the next write. A timer (before MKC-448) could
    age the file before a slow first write, or stop the worker before the next one."""
    beat = tmp_path / "heartbeat"
    monkeypatch.setenv("MKC_WORKER_HEARTBEAT_FILE", str(beat))
    monkeypatch.setenv("MKC_WORKER_POLL_SECONDS", "0.05")
    stop = threading.Event()
    aged = threading.Event()
    timed_out = threading.Event()
    touch = Executor._touch

    def touch_and_age(self: Executor) -> None:
        touch(self)
        if not aged.is_set():  # after the first write, make the file look old
            os.utime(beat, (OLD, OLD))
            aged.set()
        else:  # a later write touched it again
            stop.set()

    def end_run() -> None:  # ends a hung test only
        timed_out.set()
        stop.set()

    monkeypatch.setattr(Executor, "_touch", touch_and_age)
    watchdog = threading.Timer(TIMEOUT, end_run)
    watchdog.start()
    try:
        run(stop)
    finally:
        watchdog.cancel()

    assert aged.is_set()
    assert not timed_out.is_set(), "no heartbeat write after the ageing; the watchdog ended it"
    assert beat.stat().st_mtime > OLD + 1  # a later poll touched it again


def test_no_heartbeat_file_when_not_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MKC_WORKER_HEARTBEAT_FILE", raising=False)
    monkeypatch.setenv("MKC_WORKER_POLL_SECONDS", "0.05")
    monkeypatch.chdir(tmp_path)

    _run_briefly(0.15)

    assert list(tmp_path.iterdir()) == []


def test_fresh_heartbeat_is_healthy(tmp_path: Path) -> None:
    beat = tmp_path / "heartbeat"
    beat.touch()
    assert health.is_fresh(beat, max_age_seconds=30)


def test_stale_heartbeat_is_unhealthy(tmp_path: Path) -> None:
    beat = tmp_path / "heartbeat"
    beat.touch()
    os.utime(beat, (OLD, OLD))
    assert not health.is_fresh(beat, max_age_seconds=30)


def test_missing_heartbeat_is_unhealthy(tmp_path: Path) -> None:
    assert not health.is_fresh(tmp_path / "missing", max_age_seconds=30)


def test_health_command_exit_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    beat = tmp_path / "heartbeat"
    monkeypatch.setenv("MKC_WORKER_HEARTBEAT_FILE", str(beat))
    monkeypatch.setenv("MKC_WORKER_HEARTBEAT_MAX_AGE_SECONDS", "30")

    assert health.main() == 1  # missing
    beat.touch()
    assert health.main() == 0  # fresh
    os.utime(beat, (OLD, OLD))
    assert health.main() == 1  # stale


def test_health_command_fails_when_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_WORKER_HEARTBEAT_FILE", raising=False)
    assert health.main() == 1
