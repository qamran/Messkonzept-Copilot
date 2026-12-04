"""MKC-436 item 2, the development agent's tests (lane A, wave 12; coordinator ruling 10).

After an arm fails with an unexpected error, E4 starts no further arm (its cause, such as
the database, is likely to hit the next arm too, and the live run is paid): the arms not
started are named in `not_run`, and the failed arm's logged model cost counts in the spend
and is named in `failed`. No model call: the scripted fake of `test_e4_runner`.
"""

from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.faults import FaultPlan
from mkc.harness.runner import execute_run as real_execute_run
from tests.eval.test_e4_runner import N_ITEMS, STEP_COST, run

PLANS = {"no_faults": FaultPlan(), "rate_limit": FaultPlan(rate_limit_at=2)}


class _Boom(RuntimeError):
    pass


def _fail_after_calls(call: int, monkeypatch: pytest.MonkeyPatch, *, run_first: bool) -> list[int]:
    """`execute_run` raising `_Boom` on its `call`-th call; with `run_first` that call runs
    the arm's items first (so the run has logged model calls), then raises."""
    calls: list[int] = []

    def wrapped(*args: Any, **kwargs: Any) -> Any:
        calls.append(len(calls) + 1)
        if len(calls) == call:
            if run_first:
                real_execute_run(*args, **kwargs)
            raise _Boom("database gone")
        return real_execute_run(*args, **kwargs)

    monkeypatch.setattr("mkc.eval.e4.execute_run", wrapped)
    return calls


def test_no_arm_starts_after_a_failed_one_and_the_rest_are_not_run(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _fail_after_calls(1, monkeypatch, run_first=False)
    report = run(sessions, plans=PLANS)
    assert calls == [1], "no execute_run after the failed arm"
    assert [f["arm"] for f in report["failed"]] == ["no_faults:full"]
    assert report["not_run"] == ["no_faults:baseline", "rate_limit:full", "rate_limit:baseline"]
    assert report["arms"] == {} and report["chart"] == []
    assert [c["key"] for c in report["cases"]] == ["no_faults:full"]
    notes = " ".join(report["notes"])
    assert "after the failed arm" in notes and "rate_limit:baseline" in notes
    assert "max_eur" not in notes, "no --max-eur was given"


def test_the_failed_arms_logged_cost_counts_in_the_spend(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second arm (`no_faults:baseline`) runs its items, then raises: its model calls
    are in `run_log` and count in `max_eur`'s spend and the failed entry."""
    _fail_after_calls(2, monkeypatch, run_first=True)
    report = run(sessions, plans={"no_faults": FaultPlan()})
    (failed,) = report["failed"]
    assert failed["arm"] == "no_faults:baseline"
    assert failed["cost_eur"] == pytest.approx(2 * N_ITEMS * STEP_COST)
    assert failed["run_id"] != report["arms"]["no_faults"]["full"]["run_id"]
    assert any(f"EUR {failed['cost_eur']}" in note for note in report["notes"])


def test_a_bad_client_is_a_failed_arm_with_no_run(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    from mkc.eval.e4 import run_e4
    from tests.eval.test_e4_runner import LIMITS, items

    def broken(_tracers: Any) -> Any:
        raise _Boom("no key")

    report = run_e4(sessions=sessions, make_client=broken, items=items(),
                    plans={"no_faults": FaultPlan()}, limits=LIMITS)  # fmt: skip
    assert report["failed"] == [
        {"arm": "no_faults:full", "error": "_Boom: no key", "run_id": None, "cost_eur": 0.0}
    ]
    assert report["not_run"] == ["no_faults:baseline"]
