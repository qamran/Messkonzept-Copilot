"""MKC-32 (E4): red tests for the CLI block `mkc eval e4` (lane A, wave 11; rulings 3 and 5).

Pinned options:

- `--items FILE` (required): the work, a YAML list in the format of `mkc run start --items`;
- `--faults FILE` (default `backend/data/e4_faults.yaml`): the fault plans; the file must
  hold the no-fault arm `no_faults`;
- `--plan NAME` (repeatable): run only these fault plans, always with `no_faults`;
- `--out DIR` (default `mkc.eval.report.REPORTS_DIR`): where the report and chart data go.

The model client comes from `mkc.cli.make_client(settings, tracers)` (`MKC_MODEL_MODE`, so
replay by default); the tests swap in the scripted agent. A bad input exits 2 before any run.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from mkc.cli import app
from mkc.db.models import Run
from tests.eval.test_e4_runner import FAULT_TYPES, MODES, items, make_client_factory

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


def e4(bench: dict[str, Any], *extra: str) -> Any:
    args = ["eval", "e4", "--items", str(bench["items"]), "--out", str(bench["out"]), *extra]
    return runner.invoke(app, args)


def _report(out: Path) -> dict[str, Any]:
    (path,) = out.glob("*-e4.json")
    return json.loads(path.read_text(encoding="utf-8"))


def _runs(engine: Engine) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(Run)) or 0


def test_e4_runs_every_plan_and_writes_report_and_chart(bench: dict[str, Any]) -> None:
    """Without `--faults`, the plans of `backend/data/e4_faults.yaml`."""
    result = e4(bench)
    assert result.exit_code == 0, result.output
    out = bench["out"]
    assert len(list(out.glob("*-e4.json"))) == 1
    assert len(list(out.glob("*-e4.md"))) == 1
    assert len(list(out.glob("*-e4-chart.csv"))) == 1
    (json_path,) = out.glob("*-e4.json")
    assert str(json_path) in result.output
    report = _report(out)
    assert set(report["arms"]) == {"no_faults", *FAULT_TYPES}
    for plan in report["arms"]:
        assert set(report["arms"][plan]) == set(MODES)
        assert report["arms"][plan]["full"]["repeated_side_effects"] == 0
    assert _runs(bench["engine"]) == 2 * (1 + len(FAULT_TYPES))


def test_e4_reads_the_given_fault_file(bench: dict[str, Any], tmp_path: Path) -> None:
    faults = tmp_path / "faults.yaml"
    faults.write_text("no_faults: {}\nlate_kill:\n  kill_at_turn: 5\n", encoding="utf-8")
    result = e4(bench, "--faults", str(faults))
    assert result.exit_code == 0, result.output
    assert set(_report(bench["out"])["arms"]) == {"no_faults", "late_kill"}


def test_plan_picks_fault_arms_and_keeps_the_no_fault_arm(bench: dict[str, Any]) -> None:
    result = e4(bench, "--plan", "kill_at_turn", "--plan", "malformed")
    assert result.exit_code == 0, result.output
    assert set(_report(bench["out"])["arms"]) == {"no_faults", "kill_at_turn", "malformed"}
    assert _runs(bench["engine"]) == 6


def test_an_unknown_plan_exits_2_before_any_run(bench: dict[str, Any]) -> None:
    result = e4(bench, "--plan", "no_such_plan")
    assert result.exit_code == 2
    assert "no_such_plan" in result.output
    assert _runs(bench["engine"]) == 0
    assert not bench["out"].exists() or not list(bench["out"].iterdir())


def test_a_fault_file_without_the_no_fault_arm_exits_2(
    bench: dict[str, Any], tmp_path: Path
) -> None:
    faults = tmp_path / "faults.yaml"
    faults.write_text("kill:\n  kill_at_turn: 3\n", encoding="utf-8")
    result = e4(bench, "--faults", str(faults))
    assert result.exit_code == 2
    assert "no_faults" in result.output
    assert _runs(bench["engine"]) == 0


def test_a_bad_items_file_exits_2(bench: dict[str, Any]) -> None:
    bench["items"].write_text("- concept_key: MK-1\n", encoding="utf-8")  # no hash, no task
    result = e4(bench)
    assert result.exit_code == 2
    assert bench["items"].name in result.output
    assert _runs(bench["engine"]) == 0


def test_items_is_required(bench: dict[str, Any]) -> None:
    result = runner.invoke(app, ["eval", "e4", "--out", str(bench["out"])])
    assert result.exit_code == 2
    # Typer forces a Rich terminal when GITHUB_ACTIONS (or FORCE_COLOR, PY_COLORS) is set, as
    # in CI; Rich then styles the "-" and "-items" of its usage error apart. Read the plain
    # text (changed by the development agent after CI failed; the same fix as MKC-52's 16d0d76).
    assert "--items" in re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert _runs(bench["engine"]) == 0
