"""MKC-32 (E4): the development agent's tests for what the red acceptance tests leave open.

- an arm that ends without a kill and without every draft is reported incomplete, once;
- a fault that never fires is reported as not injected, and the case fails;
- each run is leased while E4 works on it, so no worker takes it (PR #167 finding 5);
- the `model_mode` label can be set by the caller (the scripted report) and then no spend
  is reported; recovery times are measured inside the arm;
- `mkc eval e4` exits 1 when a full case fails, after the report is written.
"""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.db.models import Run
from mkc.harness.faults import FaultPlan, load_fault_plans
from mkc.harness.limits import Limits
from mkc.models.client import CallTrace, ModelClient
from mkc.worker.lease import claim_run
from tests.eval.test_e4_runner import E4_FILE, LIMITS, STEP_COST, items, make_client_factory, run


def test_an_arm_that_stops_without_a_kill_is_incomplete_and_runs_once(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """One step per item is not enough for a draft: every item fails, no process is added."""
    limits = Limits(max_steps_item=1, backoff_base_s=0.001, backoff_max_s=0.001)
    report = run(sessions, plans={"no_faults": FaultPlan()}, limits=limits)
    for mode in ("full", "baseline"):
        a = report["arms"]["no_faults"][mode]
        assert (a["completed"], a["completion_rate"], a["attempts"]) == (0, 0.0, 1), mode
        assert a["steps"] == 3, mode  # one billed call per item
    cases = {c["key"]: c["passed"] for c in report["cases"]}
    assert cases == {"no_faults:full": False, "no_faults:baseline": False}


def test_a_fault_that_never_fires_is_not_counted_and_fails_the_case(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    plans = {"no_faults": FaultPlan(), "too_late": FaultPlan(kill_at_turn=50)}
    report = run(sessions, plans=plans)
    for mode in ("full", "baseline"):
        a = report["arms"]["too_late"][mode]
        assert (a["faults_injected"], a["attempts"], a["recovery_s"]) == (0, 1, None), mode
        assert a["completed"] == 3, mode
    assert {c["cost_eur"] for c in report["cases"]} == {"0.001800"}  # text, for the Markdown
    cases = {c["key"]: c["passed"] for c in report["cases"]}
    assert cases["too_late:full"] is False  # the arm measured nothing
    assert cases["no_faults:full"] is True


def test_each_run_is_leased_while_e4_works_on_it(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """A worker on the same database must not take an arm's run (it has no fault plan)."""
    from mkc.eval.e4 import run_e4

    _, make_client = make_client_factory()
    claimed: list[Any] = []

    def worker_tries(trace: CallTrace) -> None:
        with sessions.begin() as session:
            claimed.append(claim_run(session, owner="worker-1", lease_seconds=5))

    def factory(tracers: Sequence[Any]) -> ModelClient:
        return make_client([*tracers, worker_tries])

    plans = load_fault_plans(E4_FILE)
    report = run_e4(sessions=sessions, make_client=factory, items=items(), limits=LIMITS,
                    plans={k: plans[k] for k in ("no_faults", "kill_at_turn")})  # fmt: skip
    assert claimed and all(c is None for c in claimed)
    with Session(engine) as session:
        owners = list(session.scalars(select(Run.lease_owner)))
    assert owners == [None] * 4  # released when the arm ends
    assert report["arms"]["kill_at_turn"]["full"]["completed"] == 3


def test_the_caller_can_label_the_model_mode_and_then_no_spend_is_reported(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    report = run(sessions, plans={"no_faults": FaultPlan()}, model_mode="scripted",
                 notes=["made by a test"])  # fmt: skip
    assert report["model_mode"] == "scripted"
    assert report["spend_eur"] == 0.0  # nothing was paid; the arms keep their nominal cost
    assert report["arms"]["no_faults"]["full"]["cost_eur"] == pytest.approx(6 * float(STEP_COST))
    assert "made by a test" in report["notes"]
    assert report["metrics"]["overhead_steps"] == report["overhead"]["steps"] == 0


def _slow(seconds: float) -> Callable[[Sequence[Any]], ModelClient]:
    """A client whose every reply takes `seconds` (through a trace hook, after the call)."""
    import time

    _, make_client = make_client_factory()
    return lambda tracers: make_client([lambda trace: time.sleep(seconds), *tracers])


def test_recovery_runs_from_the_fault_to_the_next_reply_or_to_the_end_after_a_kill(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """In the process: until the next model reply arrives (here the 0.05 s backoff of the
    429 and one reply). After a kill: until the run has ended (full: the 4 calls left;
    baseline: all 6 again)."""
    from mkc.eval.e4 import run_e4

    plans = load_fault_plans(E4_FILE)
    limits = Limits(max_steps_item=6, backoff_base_s=0.05, backoff_max_s=0.05)
    chosen = {k: plans[k] for k in ("no_faults", "rate_limit", "kill_at_turn")}
    report = run_e4(sessions=sessions, make_client=_slow(0.02), items=items(), limits=limits,
                    plans=chosen)  # fmt: skip
    for mode in ("full", "baseline"):
        limited = report["arms"]["rate_limit"][mode]
        assert 0.05 <= limited["recovery_s"] < limited["wall_s"], mode
    full, base = (report["arms"]["kill_at_turn"][m] for m in ("full", "baseline"))
    assert 4 * 0.02 <= full["recovery_s"] < full["wall_s"]
    assert 6 * 0.02 <= base["recovery_s"] < base["wall_s"]
    assert (full["saves"], base["saves"]) == (3, 4)  # the ok `save_draft` calls in `run_log`
    assert (full["repeated_saves"], base["repeated_saves"]) == (0, 1)


def test_the_cli_exits_1_when_a_full_case_fails_after_writing_the_report(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, make_client = make_client_factory()
    monkeypatch.setattr("mkc.cli.make_client", lambda settings, tracers: make_client(tracers))
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump([s.model_dump() for s in items()]), encoding="utf-8")
    faults = tmp_path / "faults.yaml"
    faults.write_text("no_faults: {}\ntoo_late:\n  kill_at_turn: 50\n", encoding="utf-8")
    out = tmp_path / "reports"
    result = CliRunner().invoke(
        app, ["eval", "e4", "--items", str(path), "--faults", str(faults), "--out", str(out)]
    )
    assert result.exit_code == 1, result.output
    assert "too_late:full" in result.output
    assert len(list(out.glob("*-e4.json"))) == 1
