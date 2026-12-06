"""MKC-487 items 1-4: resume and inline-lease hardening (red tests, lane A, wave 13; PR #462
review comment 7419155006 notes 1-4, coordinator ruling A1).

Pinned:

1. `resume_run` flushes the `stopped -> running` change itself before `claim_run`'s SELECT:
   with a session whose autoflush is off, a `stopped` run is still resumed and leased (today
   it is refused as "leased by None").
2. `resume_run` (and `start_run`, which has the same `lease_seconds=0.0` default) given a
   `lease_owner` but no `lease_seconds` never makes a lease that is already expired: either it
   refuses (`TypeError` or `ValueError`, nothing changed) or it takes the length from the
   setting (`MKC_WORKER_LEASE_SECONDS`). Both are accepted; the development agent picks one
   and records it as a decision (204-206).
3. `_process`'s own exit-1 refusal (the run was taken by another owner while the executor was
   built) names the lease holder, as the runbook's exit-code line says; the holder's lease is
   left alone.
4. An error after the resume's (or `start --inline`'s) commit and before `_process`'s `try`
   releases the CLI's lease. Two places are hit, one at a time, each fault one-shot: the
   command's own `typer.echo` after the commit ("resuming" / "created"), and the second
   `_sessions()` call (the first one inside `_process`). The exit code and message are not
   pinned.

No model call: the scripted fake of `tests/test_cli.py`.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import typer
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.cli import _sessions
from mkc.config import get_settings
from mkc.db.models import Run
from mkc.harness.mode import HarnessMode
from mkc.harness.start import CannotResume, ItemSpec, resume_run, start_run
from mkc.worker.main import build_executor
from tests.harness.conftest import engine, make_run
from tests.harness.test_baseline import READ, saved
from tests.models.fakes import FakeChatModel
from tests.test_cli import items, mkc, model, run_row
from tests.test_cli_resume_lease import _created, _lease, _row, _set

__all__ = ["engine", "items", "model"]

OWNER = "cli-hardening-487"
HOLDER = "worker-holder-487"


def _live_seconds(engine: Engine, run_id: int) -> tuple[str | None, float | None]:
    """The run's lease owner and how many seconds its lease still has (database clock)."""
    with Session(engine) as session:
        owner, left = session.execute(
            select(Run.lease_owner, func.extract("epoch", Run.lease_expires_at - func.now()))
            .where(Run.id == run_id)
        ).one()  # fmt: skip
    return owner, None if left is None else float(left)


# --- item 1: an explicit flush before claim_run's SELECT -----------------------------------


def test_resume_run_leases_a_stopped_run_with_autoflush_off(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    _set(engine, run_id, stop_reason="wall_time")
    with Session(engine, autoflush=False) as session, session.begin():
        before = resume_run(session, run_id, lease_owner=OWNER, lease_seconds=60)
    assert before == ("stopped", "wall_time")
    owner, left = _live_seconds(engine, run_id)
    assert _row(engine, run_id)[0] == "running"
    assert owner == OWNER and left is not None and left > 0, (owner, left)


def test_guard_resume_run_with_autoflush_on_still_leases(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    with Session(engine) as session, session.begin():
        resume_run(session, run_id, lease_owner=OWNER, lease_seconds=60)
    owner, left = _live_seconds(engine, run_id)
    assert owner == OWNER and left is not None and left > 0


# --- item 2: an owner without lease_seconds never gets an expired lease --------------------


def _refused_or_defaulted(engine: Engine, run_id: int, call: Callable[[], Any],
                          before: tuple[Any, ...]) -> None:  # fmt: skip
    try:
        call()
    except CannotResume:  # a ValueError, but a setup mistake here, not the refusal pinned
        raise
    except (TypeError, ValueError):
        assert _row(engine, run_id) == before, "refused, but the row changed"
        return
    owner, left = _live_seconds(engine, run_id)
    want = get_settings().worker_lease_seconds
    assert owner == OWNER
    assert left is not None and left > want / 2, (
        f"lease of {left} s left; want about the setting's {want} s (or a refusal)"
    )


def test_resume_run_with_an_owner_but_no_lease_seconds_is_refused_or_defaulted(
    engine: Engine,
) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    before = _row(engine, run_id)

    def call() -> None:
        with Session(engine) as session, session.begin():
            resume_run(session, run_id, lease_owner=OWNER)

    _refused_or_defaulted(engine, run_id, call, before)


def test_start_run_with_an_owner_but_no_lease_seconds_is_refused_or_defaulted(
    engine: Engine,
) -> None:
    spec = ItemSpec(concept_key="MK-1", document_hash="sha256:doc", task={"n": 1})
    sessions = sessionmaker(bind=engine)

    def make_documents(*_: Any) -> Any:  # pragma: no cover - specs given, never called
        raise AssertionError("no operator")

    try:
        started = start_run(
            get_settings(), sessions, mode=HarnessMode.FULL, make_documents=make_documents,
            specs=[spec], lease_owner=OWNER,
        )  # fmt: skip
    except (TypeError, ValueError):
        with Session(engine) as session:
            assert session.scalars(select(Run)).first() is None, "refused, but a run was made"
        return
    owner, left = _live_seconds(engine, started.run_id)
    want = get_settings().worker_lease_seconds
    assert owner == OWNER
    assert left is not None and left > want / 2, (
        f"lease of {left} s left; want about the setting's {want} s (or a refusal)"
    )


# --- item 3: _process's own exit-1 message names the holder --------------------------------


class _TakenWhileBuilding:
    """Wraps the real `build_executor`: while it is built, another owner takes the run with a
    live lease (as after the CLI's lease expired), so the executor's claim gets nothing."""

    def __init__(self, engine: Engine, run_id: int) -> None:
        self.engine, self.run_id, self.calls = engine, run_id, 0
        self.real = build_executor

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        _lease(self.engine, self.run_id, HOLDER, "5 minutes")
        return self.real(*args, **kwargs)


@pytest.mark.parametrize("command", ["resume", "start"])
def test_the_exit_1_of_process_names_the_holder(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch,
    command: str,
) -> None:  # fmt: skip
    args: tuple[str, ...]
    if command == "resume":
        run_id = _created(items)
        _set(engine, run_id, state="stopped", stop_reason="wall_time")
        args = ("run", "resume", str(run_id), "--inline")
    else:
        run_id = 1  # the first run of the truncated database
        args = ("run", "start", "--items", str(items), "--inline")
    window = _TakenWhileBuilding(engine, run_id)
    monkeypatch.setattr("mkc.cli.build_executor", window)
    model.responses = [READ, saved(1), saved(2)]
    result = mkc(*args)
    assert window.calls == 1, result.output
    assert result.exit_code == 1, result.output
    assert HOLDER in result.output, f"the holder is not named: {result.output!r}"
    owner, left = _live_seconds(engine, run_id)
    assert owner == HOLDER and left is not None and left > 0, "the holder's lease was touched"
    assert model.seen == []


# --- item 4: an error after the commit and before _process's try releases the lease --------


class _OneShot:
    """Raises once, on the call `when` picks; every other call goes to `real`."""

    def __init__(self, real: Callable[..., Any], when: Callable[[int, tuple[Any, ...]], bool]):
        self.real, self.when, self.calls, self.fired = real, when, 0, 0

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        if not self.fired and self.when(self.calls, args):
            self.fired += 1
            raise RuntimeError("injected after the commit (MKC-487 item 4)")
        return self.real(*args, **kwargs)


def _echo_fault(word: str) -> Callable[[int, tuple[Any, ...]], bool]:
    return lambda _n, args: bool(args) and isinstance(args[0], str) and word in args[0]


@pytest.mark.parametrize("place", ["echo", "sessions"])
@pytest.mark.parametrize("command", ["resume", "start"])
def test_an_error_before_process_try_releases_the_cli_lease(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch,
    command: str, place: str,
) -> None:  # fmt: skip
    args: tuple[str, ...]
    if command == "resume":
        run_id = _created(items)
        _set(engine, run_id, state="stopped", stop_reason="wall_time")
        args = ("run", "resume", str(run_id), "--inline")
        word = "resuming"
    else:
        run_id = 1
        args = ("run", "start", "--items", str(items), "--inline")
        word = "created"
    if place == "echo":
        fault = _OneShot(typer.echo, _echo_fault(word))
        monkeypatch.setattr(typer, "echo", fault)
    else:  # the first call makes the lease's transaction; the second is _process's
        fault = _OneShot(_sessions, lambda n, _args: n == 2)
        monkeypatch.setattr("mkc.cli._sessions", fault)
    built: list[int] = []

    def build(*a: Any, **k: Any) -> Any:
        built.append(1)
        return build_executor(*a, **k)

    monkeypatch.setattr("mkc.cli.build_executor", build)
    model.responses = [READ, saved(1), saved(2)]
    result = mkc(*args)
    assert fault.fired == 1, f"the fault did not fire: {result.output!r}"
    assert built == [], "the fault came too late: the executor was built"
    assert result.exit_code != 0, result.output
    assert run_row(engine, run_id).lease_owner is None, "the CLI's lease is still held"
    assert model.seen == []
