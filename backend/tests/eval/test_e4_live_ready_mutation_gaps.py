"""MKC-436 (E4): the test agent's gap test from the mutation pass (lane A, wave 12).

It kills a hand mutant the acceptance and development tests let live (the lane file,
"Mutation pass (MKC-436)"): M2, a failed arm's model cost left out of the report's spend.
No model call: the scripted fake of `test_e4_runner`.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.faults import FaultPlan
from mkc.harness.runner import execute_run as real_execute_run
from tests.eval.test_e4_runner import STEP_COST, run


class _AfterTheWork(RuntimeError):
    pass


def test_a_failed_arms_model_cost_counts_in_the_spend(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second arm (`no_faults:baseline`) makes its six calls and then raises: its cost is
    named with it and is part of `spend_eur` (the scripted fake reports `live`, so the
    spend is reported)."""
    calls: list[int] = []

    def wrapped(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        result = real_execute_run(*args, **kwargs)
        if len(calls) == 2:
            raise _AfterTheWork("after the calls")
        return result

    monkeypatch.setattr("mkc.eval.e4.execute_run", wrapped)
    report = run(sessions, plans={"no_faults": FaultPlan()})
    (failed,) = report["failed"]
    six = round(6 * STEP_COST, 6)
    assert failed["arm"] == "no_faults:baseline"
    assert failed["cost_eur"] == six
    assert report["arms"]["no_faults"]["full"]["cost_eur"] == six
    assert report["spend_eur"] == round(2 * six, 6)
