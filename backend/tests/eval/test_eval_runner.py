"""MKC-31 (development agent): the coordinator's rulings that the pinned tests do not cover.

- ruling 5: the whole run's spend as its own field, `run_spend_eur`, beside the report's
  items' `spend_eur`;
- ruling 2: E2 also reports recall (a printed code among the candidates) and the mean set
  size;
- ruling 6: E9 as a suite, `mkc eval run --suite e9 --run ID`, from the stored turns;
- ruling 7: an operator without verified gold gives set size 0 and no cases, no error, and
  the report says so.

Same synthetic run as `test_eval_cli.py` (its fixtures are reused); no model call but the
scripted fake, no read of the local lane database.
"""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from tests.eval.bench import key
from tests.eval.test_eval_cli import SPLIT, run_e1, written
from tests.eval.test_eval_cli import bench as bench  # a fixture
from tests.eval.test_eval_cli import model as model  # a fixture
from tests.models.fakes import FakeChatModel

runner = CliRunner()
RUN_SPEND = Decimal("0.150000")  # every turn of the run: 0.01 + 0.02 + 0.04 + 0.08
SACHSEN = "sachsennetze:2-1"


def with_sachsen(tmp_path: Path) -> None:
    """The split file of `bench` with a SachsenNetze key on the test side (no gold for it)."""
    (tmp_path / "gold_split.yaml").write_text(f"{SPLIT}- {SACHSEN}\n", encoding="utf-8")


def run_suite(bench: dict[str, Any], suite: str, *extra: str) -> Any:
    return runner.invoke(
        app,
        ["eval", "run", "--suite", suite, "--split", "test", "--out", str(bench["out"]), *extra],
    )


def markdown(out: Path, suite: str) -> str:
    return next(out.glob(f"*-{suite}.md")).read_text(encoding="utf-8")


def test_e1_reports_the_whole_runs_spend_apart(bench: dict[str, Any]) -> None:
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    assert Decimal(str(report["spend_eur"])) == Decimal("0.070000")
    assert Decimal(str(report["run_spend_eur"])) == RUN_SPEND
    assert "0.15" in markdown(bench["out"], "e1")


def test_e1_names_an_operator_without_verified_gold(bench: dict[str, Any], tmp_path: Path) -> None:
    with_sachsen(tmp_path)
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    assert report["operators"]["sachsennetze"] == {"gold": 0, "drafted": 0}
    assert report["operators"]["stromnetz-berlin"] == {"gold": 3, "drafted": 2}
    assert report["set_sizes"] == {"gold": 3, "drafted": 2, "edited": 0}
    assert not [c for c in report["cases"] if c["key"].startswith("sachsennetze:")]
    assert "sachsennetze: no verified gold" in markdown(bench["out"], "e1")


def test_e1_cases_carry_counts_not_text(bench: dict[str, Any]) -> None:
    """A case shows which fields missed, as counts; no field value leaves the database."""
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    cases = {c["key"]: c for c in report["cases"]}
    assert cases[key("7.1")]["misses"] == {"components": {"fp": 0, "fn": 1}}
    assert cases[key("4.4")]["misses"] == {}
    assert "Erzeugungsanlagen" not in json.dumps(report, ensure_ascii=False)


def test_e1_needs_a_run(bench: dict[str, Any]) -> None:
    result = run_suite(bench, "e1")
    assert result.exit_code == 2, result.output
    assert "--run" in result.output


def test_e2_reports_recall_and_the_mean_set_size(
    bench: dict[str, Any], model: FakeChatModel, tmp_path: Path
) -> None:
    with_sachsen(tmp_path)
    result = run_suite(bench, "e2")
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e2")
    metrics = report["metrics"]
    # each bench topology fits 133, 125 and 159 (Z1 over Z2, G on Z2): 5.1 and 7.1 find 133
    assert metrics["mean_set_size"] == pytest.approx(3.0)
    assert metrics["recall"] == pytest.approx(2 / 3)
    assert (metrics["top1"], metrics["top2"]) == (0.0, 0.0)
    assert report["operators"]["sachsennetze"] == {"gold": 0, "cases": 0}
    assert report["set_sizes"] == {"gold": 3, "cases": 3}
    text = markdown(bench["out"], "e2")
    assert "sachsennetze: no verified gold" in text
    assert "recall" in text


def test_e9_reports_the_trajectory_of_each_item(bench: dict[str, Any]) -> None:
    result = run_suite(bench, "e9", "--run", str(bench["run"]))
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e9")
    cases = {c["key"]: c for c in report["cases"]}
    assert set(cases) == {key("4.4"), key("5.1"), key("7.1")}  # 5 is dev; 8 has no item
    assert cases[key("4.4")]["passed"] is False  # one read_diagram turn, no save_draft
    assert cases[key("4.4")]["steps"] == 1
    assert report["set_sizes"] == {"items": 3, "completed": 0}
    metrics = report["metrics"]
    assert metrics["completion_rate"] == 0.0
    assert metrics["tool_choice_accuracy"] == 1.0
    assert metrics["valid_args_rate"] == 1.0
    assert metrics["refused"] == 0
    assert Decimal(str(report["spend_eur"])) == Decimal("0.070000")
    assert "openrouter:vendor/extractor-x" in report["models"]
