"""MKC-32 (E4): the development agent's tests for what the red acceptance tests leave open.

- an arm that ends without a kill and without every draft is reported incomplete, once;
- a fault that never fires is reported as not injected, and the case fails;
- each run is leased while E4 works on it, so no worker takes it (PR #167 finding 5);
- the `model_mode` label can be set by the caller (the scripted report) and then no spend
  is reported; recovery times are measured inside the arm;
- `mkc eval e4` exits 1 when a full case fails, after the report is written, and 2 for
  a model setup that can't work;
- E4 runs on recordings (`replay`), the fault arms included;
- the committed scripted report says what it is, and its generator works.
"""

import json
from collections.abc import Callable, Sequence
from datetime import datetime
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
from mkc.models.replay import ReplayStore
from mkc.worker.lease import claim_run
from tests.eval.test_e4_runner import (
    E4_FILE,
    LIMITS,
    STEP_COST,
    ScriptedAgent,
    items,
    make_client_factory,
    run,
)
from tests.harness.test_loop import config
from tests.models.fakes import ai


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
    assert (full["repeated_enqueues"], base["repeated_enqueues"]) == (0, 1)  # MK-1 was queued
    assert (full["repeated_side_effects"], base["repeated_side_effects"]) == (0, 2)
    assert full["repeated_stored"] == 0  # the rows of the run's keys beyond one per key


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


def test_the_cli_exits_2_for_a_model_setup_that_cannot_work(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The default mode is replay; without a replay folder no client can be built. Nothing
    is run and no run is left behind."""
    monkeypatch.setenv("MKC_MODEL_MODE", "replay")
    monkeypatch.setenv("MKC_MODEL_REPLAY_DIR", "")
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump([s.model_dump() for s in items()]), encoding="utf-8")
    out = tmp_path / "reports"
    result = CliRunner().invoke(app, ["eval", "e4", "--items", str(path), "--out", str(out)])
    assert result.exit_code == 2, result.output
    assert "MKC_MODEL_REPLAY_DIR" in result.output
    with Session(engine) as session:
        assert list(session.scalars(select(Run.id))) == []
    assert not out.exists()


def test_e4_runs_on_recordings_the_fault_arms_included(
    engine: Engine, sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    """Record every arm once, then replay: the same steps, no model, no spend, and the report
    says `replay` (decision 60 (6): a fault arm's requests differ from the no-fault arm's)."""
    from mkc.eval.e4 import run_e4

    store = ReplayStore(tmp_path / "recordings")
    agent = ScriptedAgent(responses=[ai("unused")])

    def factory(mode: str) -> Callable[[Sequence[Any]], ModelClient]:
        return lambda tracers: ModelClient(
            config(), lambda provider, name, timeout: agent, mode=mode,  # type: ignore[arg-type]
            store=store, tracers=list(tracers),
        )  # fmt: skip

    plans = load_fault_plans(E4_FILE)
    kw: dict[str, Any] = {"sessions": sessions, "items": items(), "plans": plans, "limits": LIMITS}
    recorded = run_e4(make_client=factory("record"), **kw)
    calls = len(agent.seen)
    replayed = run_e4(make_client=factory("replay"), **kw)
    assert len(agent.seen) == calls  # the replay never reached the model
    assert (recorded["model_mode"], replayed["model_mode"]) == ("record", "replay")
    assert recorded["spend_eur"] > 0 and replayed["spend_eur"] == 0.0
    assert all(c["passed"] for c in replayed["cases"] if c["key"].endswith(":full"))
    for plan, modes in recorded["arms"].items():
        for mode, arm in modes.items():
            again = replayed["arms"][plan][mode]
            for field in ("steps", "cost_eur", "completed", "repeated_side_effects", "attempts"):
                assert again[field] == arm[field], (plan, mode, field)


def test_the_committed_scripted_report_says_what_it_is() -> None:
    root = Path(__file__).resolve().parents[3]
    found = [json.loads(p.read_text(encoding="utf-8"))
             for p in (root / "eval" / "reports").glob("*-e4.json")]  # fmt: skip
    (report,) = [r for r in found if r["model_mode"] == "scripted"]
    assert report["spend_eur"] == 0.0  # nothing was paid
    notes = " ".join(report["notes"])
    assert "not real model behaviour" in notes and "MKC-365" in notes
    assert not any("gemini" in m or "claude" in m for m in report["models"])


def test_the_generator_writes_a_scripted_report_from_the_committed_items(
    engine: Engine, tmp_path: Path
) -> None:
    """`tests.eval.fixtures.e4.make_report` (how the committed report is made) on the
    committed `eval/e4/items.yaml`; it refuses a database that already has runs."""
    from tests.eval.fixtures.e4.make_report import main

    now = datetime(2026, 12, 3, 14, 5)
    paths = main(tmp_path, now=now, limits=LIMITS)
    assert [p.name for p in paths] == [
        "03122026140500-e4.json", "03122026140500-e4.md", "03122026140500-e4-chart.csv",
    ]  # fmt: skip
    report = json.loads(paths[0].read_text(encoding="utf-8"))
    assert report["model_mode"] == "scripted" and report["spend_eur"] == 0.0
    assert report["set_sizes"] == {"items": 3, "plans": 6, "runs": 12}
    assert all(c["passed"] for c in report["cases"] if c["key"].endswith(":full"))
    with pytest.raises(SystemExit, match="empty"):
        main(tmp_path / "again", now=now, limits=LIMITS)
    assert not (tmp_path / "again").exists()


def test_max_eur_stops_before_the_next_arm_and_names_the_arms_not_run(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Each arm costs 6 calls (EUR 0.0018). With EUR 0.004 the third arm still starts (0.0036
    spent), the fourth does not (0.0054)."""
    report = run(sessions, max_eur=0.004)
    ran = [(plan, mode) for plan, modes in report["arms"].items() for mode in modes]
    assert ran == [("no_faults", "full"), ("no_faults", "baseline"), ("tool_timeout", "full")]
    assert report["not_run"][:2] == ["tool_timeout:baseline", "rate_limit:full"]
    assert len(report["not_run"]) == 9 and report["max_eur"] == 0.004
    assert [c["key"] for c in report["cases"]] == [f"{p}:{m}" for p, m in ran]
    assert len(report["chart"]) == 3 and report["set_sizes"]["runs"] == 3
    assert report["overhead"]["steps"] == 0  # the no-fault arm ran in both modes
    with Session(engine) as session:
        assert len(list(session.scalars(select(Run.id)))) == 3
    assert run(sessions, plans={"no_faults": FaultPlan()})["not_run"] == []


def test_the_no_fault_arm_runs_first_and_a_limit_inside_it_leaves_no_overhead(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    plans = {"kill_at_turn": FaultPlan(kill_at_turn=3), "no_faults": FaultPlan()}
    report = run(sessions, plans=plans, max_eur=0.001)
    assert list(report["arms"]) == ["no_faults"] and list(report["arms"]["no_faults"]) == ["full"]
    assert report["overhead"] == {"time_s": None, "cost_eur": None, "steps": None}
    assert report["not_run"] == ["no_faults:baseline", "kill_at_turn:full", "kill_at_turn:baseline"]
    with pytest.raises(ValueError, match="max_eur"):
        run(sessions, max_eur=0.0)


def _cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *extra: str) -> Any:
    _, make_client = make_client_factory()
    monkeypatch.setattr("mkc.cli.make_client", lambda settings, tracers: make_client(tracers))
    monkeypatch.setenv("MKC_MODEL_BACKOFF_BASE_SECONDS", "0.001")
    monkeypatch.setenv("MKC_MODEL_BACKOFF_MAX_SECONDS", "0.001")
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump([s.model_dump() for s in items()]), encoding="utf-8")
    args = ["eval", "e4", "--items", str(path), "--out", str(tmp_path / "reports"), *extra]
    return CliRunner().invoke(app, args)


def test_the_cli_refuses_a_database_that_holds_runs_unless_told_otherwise(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with Session(engine) as session:
        session.add(Run(state="done", mode="full"))
        session.commit()
    result = _cli(tmp_path, monkeypatch, "--plan", "malformed")
    assert result.exit_code == 2, result.output
    assert "--allow-existing-runs" in result.output and "1 run" in result.output
    assert not (tmp_path / "reports").exists()
    with Session(engine) as session:
        assert len(list(session.scalars(select(Run.id)))) == 1
    result = _cli(tmp_path, monkeypatch, "--plan", "malformed", "--allow-existing-runs")
    assert result.exit_code == 0, result.output
    with Session(engine) as session:
        assert len(list(session.scalars(select(Run.id)))) == 5


def test_the_cli_stops_at_max_eur_and_exits_1_naming_the_arms_not_run(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _cli(tmp_path, monkeypatch, "--max-eur", "0.004")
    assert result.exit_code == 1, result.output
    assert "tool_timeout:baseline" in result.output and "0.004" in result.output
    (path,) = (tmp_path / "reports").glob("*-e4.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert len(report["not_run"]) == 9 and report["max_eur"] == 0.004
    bad = _cli(tmp_path, monkeypatch, "--max-eur", "0", "--allow-existing-runs")
    assert bad.exit_code == 2
