"""MKC-32 (E4): red tests for the written report, its chart data, the committed scripted
report and the docs (lane A, wave 11; coordinator rulings 1, 3 and 5).

- `write_e4(report, out_dir, *, now)` writes `<ddMMyyyyHHmm>-e4.json` and `.md` the way
  MKC-31's `mkc.eval.report.write_report` names them, plus the README-ready chart data
  `<ddMMyyyyHHmm>-e4-chart.csv` (one row per arm and mode, columns `CHART_COLUMNS`).
- The runner's report made with the scripted model is committed under `eval/reports/`
  (criterion 3) with `model_mode` `scripted`, not `replay`: no provider recording is behind
  it (the coordinator's ruling of 03.12.2026 on the label; changed by the development
  agent). The live one is MKC-365's (ruling 1).
"""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.faults import load_fault_plans
from tests.eval.test_e4_runner import E4_FILE, FAULT_TYPES, LIMITS, MODES, run

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "eval" / "reports"
BACKLOG = ROOT / "docs" / "superpowers" / "plans" / "241120261500-ticket-backlog.md"
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
NOW = datetime(2026, 12, 3, 14, 5)

CHART_MUST = {
    "arm",
    "mode",
    "completion_rate",
    "cost_eur",
    "steps",
    "wall_s",
    "repeated_side_effects",
    "recovery_s",
}


def test_the_chart_columns_start_with_arm_and_mode() -> None:
    from mkc.eval.e4 import CHART_COLUMNS

    assert tuple(CHART_COLUMNS[:2]) == ("arm", "mode")
    assert set(CHART_COLUMNS) >= CHART_MUST


def _small(sessions: sessionmaker[Session]) -> dict[str, Any]:
    plans = load_fault_plans(E4_FILE)
    return run(sessions, plans={k: plans[k] for k in ("no_faults", "kill_during_approval")})


def test_write_e4_names_its_files_like_mkc31(
    engine: Engine, sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    from mkc.eval.e4 import write_e4

    report = _small(sessions)
    paths = write_e4(report, tmp_path / "out", now=NOW)
    names = sorted(p.name for p in paths)
    assert names == ["031220261405-e4-chart.csv", "031220261405-e4.json", "031220261405-e4.md"]
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == names
    data = json.loads((tmp_path / "out" / "031220261405-e4.json").read_text(encoding="utf-8"))
    assert data["suite"] == "e4"
    assert data["arms"] == report["arms"]
    md = (tmp_path / "out" / "031220261405-e4.md").read_text(encoding="utf-8")
    assert md.startswith("# Eval report: e4")
    assert "kill_during_approval" in md


def test_the_chart_csv_holds_the_report_rows(
    engine: Engine, sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    from mkc.eval.e4 import CHART_COLUMNS, write_e4

    report = _small(sessions)
    write_e4(report, tmp_path, now=NOW)
    with (tmp_path / "031220261405-e4-chart.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and list(rows[0]) == list(CHART_COLUMNS)
    assert {(r["arm"], r["mode"]) for r in rows} == {
        (p, m) for p in ("no_faults", "kill_during_approval") for m in MODES
    }
    base = next(r for r in rows if (r["arm"], r["mode"]) == ("kill_during_approval", "baseline"))
    assert int(base["repeated_side_effects"]) == 1


# --- the committed scripted report (criterion 3, ruling 3) -------------------------------


def _scripted_reports() -> list[tuple[Path, dict[str, Any]]]:
    """The committed E4 reports made with the scripted model (MKC-365's live one may sit
    beside them)."""
    found = [(p, json.loads(p.read_text(encoding="utf-8"))) for p in REPORTS.glob("*-e4.json")]
    return [(p, r) for p, r in found if r.get("model_mode") == "scripted"]


def test_the_scripted_report_is_committed() -> None:
    reports = _scripted_reports()
    assert reports, "no committed scripted E4 report in eval/reports/"
    path, report = reports[0]
    assert report["suite"] == "e4"
    assert report["spend_eur"] == 0.0  # nothing was paid
    notes = " ".join(report["notes"])
    assert "not real model behaviour" in notes and "MKC-365" in notes
    assert not any("gemini" in m or "claude" in m for m in report["models"])
    assert set(report["arms"]) == {"no_faults", *FAULT_TYPES}
    for plan, modes in report["arms"].items():
        assert set(modes) == set(MODES), plan
        assert modes["full"]["repeated_side_effects"] == 0, plan
    assert set(report["overhead"]) >= {"time_s", "cost_eur", "steps"}
    assert all(c["passed"] for c in report["cases"] if c["key"].endswith(":full"))
    assert path.with_suffix(".md").is_file()
    chart = path.with_name(path.name.replace("-e4.json", "-e4-chart.csv"))
    assert chart.is_file()
    with chart.open(encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    assert header[:2] == ["arm", "mode"] and set(header) >= CHART_MUST


# --- docs (criterion 4 as far as the repo can show it; decisions 143 to 145) -------------


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    end = text.find("\n### ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def test_the_backlog_hands_the_live_runs_to_mkc365() -> None:
    entry = _section(BACKLOG.read_text(encoding="utf-8"), "### MKC-32:")
    assert "MKC-365" in entry  # the live no-fault and fault runs moved there (ruling 1)
    assert "mkc eval e4" in entry  # the as-built note names the runner's command


@pytest.mark.parametrize("number", [143])
def test_the_decision_log_records_the_e4_build(number: int) -> None:
    rows = [
        line
        for line in DESIGN.read_text(encoding="utf-8").splitlines()
        if line.startswith(f"| {number} |")
    ]
    assert len(rows) == 1
    assert "MKC-32" in rows[0]


def test_the_generator_writes_a_scripted_report_from_the_committed_items(
    engine: Engine, tmp_path: Path
) -> None:
    """`tests.eval.fixtures.e4.make_report` (how the committed report is made) on the
    committed `eval/e4/items.yaml`; it refuses a database that already has runs."""
    from tests.eval.fixtures.e4.make_report import main

    paths = main(tmp_path, now=NOW, limits=LIMITS)
    assert [p.name for p in paths] == [
        "031220261405-e4.json", "031220261405-e4.md", "031220261405-e4-chart.csv",
    ]  # fmt: skip
    report = json.loads(paths[0].read_text(encoding="utf-8"))
    assert report["model_mode"] == "scripted" and report["spend_eur"] == 0.0
    assert report["set_sizes"] == {"items": 3, "plans": 6, "runs": 12}
    assert all(c["passed"] for c in report["cases"] if c["key"].endswith(":full"))
    with pytest.raises(SystemExit, match="empty"):
        main(tmp_path / "again", now=NOW, limits=LIMITS)
    assert not (tmp_path / "again").exists()
