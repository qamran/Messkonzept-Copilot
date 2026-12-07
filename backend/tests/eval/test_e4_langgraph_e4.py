"""MKC-55 (criterion 2; rulings A-55-4 and standing rule 13): E4 runs the LangGraph arm as
its third arm and names the three. Tier B: needs `langgraph` (see `tests.eval.langgraph_arm`:
skipped without it, failed with `MKC_TEST_LANGGRAPH=1`).

The work and the fake are MKC-32's (`tests.eval.test_e4_runner`): three items, two model
calls each, every plan of `backend/data/e4_faults.yaml`. The live E4 run of the arm is
MKC-365's (the issue's "Wave 15 scope" line).
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from tests.eval.langgraph_arm import LOOPS, require_package

require_package()  # before anything imports the arm

import yaml  # noqa: E402
from sqlalchemy import Engine, func, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from typer.testing import CliRunner  # noqa: E402

from mkc.cli import app  # noqa: E402
from mkc.db.models import Run  # noqa: E402
from mkc.harness.faults import load_fault_plans  # noqa: E402
from mkc.harness.limits import Limits  # noqa: E402
from tests.eval.test_e4_runner import (  # noqa: E402
    ARM_FIELDS,
    E4_FILE,
    FAULT_TYPES,
    KILLS,
    LIMITS,
    N_ITEMS,
    STEP_COST,
    items,
    make_client_factory,
)

PLANS = ("no_faults", *FAULT_TYPES)


def run3(sessions: sessionmaker[Session], **kw: Any) -> dict[str, Any]:
    from mkc.eval.e4 import run_e4

    _, make_client = make_client_factory()
    plans = kw.pop("plans", None) or load_fault_plans(E4_FILE)
    return run_e4(sessions=sessions, make_client=make_client, items=items(), plans=plans,
                  limits=kw.pop("limits", LIMITS), langgraph=True, **kw)  # fmt: skip


@pytest.fixture
def report(engine: Engine, sessions: sessionmaker[Session]) -> dict[str, Any]:
    return run3(sessions)


def lg(report: dict[str, Any], plan: str) -> dict[str, Any]:
    return report["arms"][plan]["langgraph"]


def test_every_plan_runs_in_the_three_arms(report: dict[str, Any]) -> None:
    from mkc.eval.e4 import LANGGRAPH

    assert LANGGRAPH == "langgraph"
    assert set(report["arms"]) == set(PLANS)
    for plan in PLANS:
        assert list(report["arms"][plan]) == list(LOOPS), plan
        for loop in LOOPS:
            assert set(report["arms"][plan][loop]) >= ARM_FIELDS | {"run_state", "stop_reason"}
    assert report["set_sizes"]["runs"] == len(LOOPS) * len(PLANS)


def test_the_report_names_the_three_arms(report: dict[str, Any], tmp_path: Path) -> None:
    from mkc.eval.e4 import write_e4

    names = report["loops"]
    assert list(names) == list(LOOPS)
    assert all(isinstance(n, str) and n.strip() for n in names.values())
    assert len(set(names.values())) == len(LOOPS)
    assert "LangGraph" in names["langgraph"]
    _, md, chart = write_e4(report, tmp_path, now=datetime(2026, 12, 7, 12, 0))
    text = md.read_text(encoding="utf-8")
    for name in names.values():
        assert name in text, name
    assert "langgraph" in chart.read_text(encoding="utf-8")


def test_the_no_fault_langgraph_arm_drafts_every_item_in_six_steps(
    report: dict[str, Any],
) -> None:
    a = lg(report, "no_faults")
    assert a["steps"] == 6
    assert float(a["cost_eur"]) == pytest.approx(6 * STEP_COST)
    assert a["completed"] == N_ITEMS and a["completion_rate"] == 1.0
    assert a["attempts"] == 1 and a["faults_injected"] == 0
    assert a["repeated_side_effects"] == 0
    assert a["recovery_s"] is None
    assert (a["run_state"], a["stop_reason"]) == ("awaiting_approval", None)  # settled


def test_each_fault_fires_once_in_the_langgraph_arm_and_every_item_completes(
    report: dict[str, Any],
) -> None:
    for plan in FAULT_TYPES:
        a = lg(report, plan)
        assert a["faults_injected"] == 1, plan
        assert a["completed"] == N_ITEMS, plan
        assert a["attempts"] == (2 if plan in KILLS else 1), plan
        assert a["repeated_side_effects"] == 0, plan  # the save is keyed, as in full mode
        assert isinstance(a["recovery_s"], float) and a["recovery_s"] >= 0, plan
        assert a["run_state"] == "awaiting_approval", plan


def test_one_case_and_one_chart_row_per_plan_and_arm(report: dict[str, Any]) -> None:
    cases = {c["key"]: c for c in report["cases"]}
    assert set(cases) == {f"{p}:{loop}" for p in PLANS for loop in LOOPS}
    assert cases["no_faults:langgraph"]["passed"] is True
    rows = {(r["arm"], r["mode"]) for r in report["chart"]}
    assert rows == {(p, loop) for p in PLANS for loop in LOOPS}


def test_each_langgraph_arm_is_its_own_run(engine: Engine, report: dict[str, Any]) -> None:
    ids = [report["arms"][p][loop]["run_id"] for p in PLANS for loop in LOOPS]
    assert len(set(ids)) == len(ids)
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Run)) == len(ids)


def test_a_run_stopped_by_a_limit_is_never_scored_as_finished(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Standing rule 13: three steps for a run of six; every arm's run is `stopped`, its
    reason reported, no case passes, each says why, and no overhead is computed."""
    plans = load_fault_plans(E4_FILE)
    limits = Limits(max_steps_run=3, max_steps_item=6, backoff_base_s=0.001,
                    backoff_max_s=0.001)  # fmt: skip
    report = run3(sessions, plans={"no_faults": plans["no_faults"]}, limits=limits)
    for loop in LOOPS:
        a = report["arms"]["no_faults"][loop]
        assert (a["run_state"], a["stop_reason"]) == ("stopped", "run_step_limit"), loop
        assert a["completed"] < N_ITEMS, loop
    cases = {c["key"]: c for c in report["cases"]}
    assert not any(c["passed"] for c in cases.values()), cases
    for case in cases.values():
        assert "run_step_limit" in case.get("note", ""), case
    assert report["overhead"] == {"time_s": None, "cost_eur": None, "steps": None}


def test_the_report_is_plain_json(report: dict[str, Any]) -> None:
    json.dumps(report)


# --- the CLI --------------------------------------------------------------------------------

runner = CliRunner()


@pytest.fixture
def bench(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    _, make_client = make_client_factory()
    monkeypatch.setattr("mkc.cli.make_client", lambda settings, tracers: make_client(tracers))
    monkeypatch.setenv("MKC_MODEL_BACKOFF_BASE_SECONDS", "0.001")
    monkeypatch.setenv("MKC_MODEL_BACKOFF_MAX_SECONDS", "0.001")
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump([s.model_dump() for s in items()]), encoding="utf-8")
    return {"engine": engine, "items": path, "out": tmp_path / "reports"}


def test_the_e4_command_runs_the_third_arm_with_langgraph(bench: dict[str, Any]) -> None:
    args = ["eval", "e4", "--items", str(bench["items"]), "--out", str(bench["out"]),
            "--plan", "kill_at_turn", "--langgraph"]  # fmt: skip
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    (path,) = bench["out"].glob("*-e4.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    for plan in ("no_faults", "kill_at_turn"):
        assert list(report["arms"][plan]) == list(LOOPS)
    with Session(bench["engine"]) as session:
        assert session.scalar(select(func.count()).select_from(Run)) == 2 * len(LOOPS)
