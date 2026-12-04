"""MKC-31 (feature 44, decision 55, design 11.5): versioned reports and the per-case diff.

Reports are written to `<out>/<ddMMyyyyHHmmss>-<suite>.json` and `.md` (the CLI's default
`<out>` is the repo's `eval/reports/`; tests always pass a temporary one). Every report
names its model ids, prompt versions, spend in EUR and set sizes, and stores pass or fail
per case. `mkc eval diff PREVIOUS CURRENT` lists the cases that passed before and fail now,
and exits 1 when there is one (the CI gate's use), else 0.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from mkc.cli import app
from tests.eval.bench import key, module

runner = CliRunner()


def report(cases: dict[str, bool], suite: str = "e1") -> dict[str, Any]:
    return {
        "suite": suite,
        "split": "test",
        "models": ["openrouter:vendor/extractor-x"],
        "prompt_versions": ["read_diagram.v1"],
        "spend_eur": "0.070000",
        "set_sizes": {"gold": 13, "drafted": 9},
        "metrics": {"exact_match": 0.25, "fields": {}},
        "cases": [{"key": k, "passed": v} for k, v in cases.items()],
    }


def test_write_report_names_both_files_by_second_and_suite(tmp_path: Path) -> None:
    data = report({key("4.4"): True})
    json_path, md_path = module("report").write_report(
        data, tmp_path, now=datetime(2026, 12, 1, 20, 5)
    )
    assert Path(json_path) == tmp_path / "01122026200500-e1.json"
    assert Path(md_path) == tmp_path / "01122026200500-e1.md"
    assert json.loads(Path(json_path).read_text(encoding="utf-8")) == data


def test_write_report_creates_the_folder(tmp_path: Path) -> None:
    out = tmp_path / "eval" / "reports"
    json_path, _ = module("report").write_report(
        report({}, suite="e2"), out, now=datetime(2026, 1, 9, 7, 3)
    )
    assert Path(json_path) == out / "09012026070300-e2.json"


def test_the_markdown_report_names_models_prompts_spend_and_set_sizes(tmp_path: Path) -> None:
    _, md_path = module("report").write_report(
        report({key("4.4"): True, key("5.1"): False}), tmp_path, now=datetime(2026, 12, 1, 20, 5)
    )
    text = Path(md_path).read_text(encoding="utf-8")
    for expected in (
        "e1",
        "openrouter:vendor/extractor-x",
        "read_diagram.v1",
        "0.07",
        "13",
        "9",
        key("5.1"),
    ):
        assert expected in text, expected


def test_regressions_are_cases_that_passed_before_and_fail_now() -> None:
    previous = report({key("4.4"): True, key("5.1"): True, key("7.1"): False})
    current = report({key("4.4"): False, key("5.1"): True, key("7.1"): False, key("8"): False})
    assert module("report").regressions(previous, current) == [key("4.4")]


def test_no_regression_when_nothing_got_worse() -> None:
    previous = report({key("4.4"): False, key("5.1"): True})
    current = report({key("4.4"): True, key("5.1"): True})
    assert module("report").regressions(previous, current) == []


def write(path: Path, data: dict[str, Any]) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_eval_diff_lists_the_regressed_cases_and_exits_1(tmp_path: Path) -> None:
    previous = write(tmp_path / "a.json", report({key("4.4"): True, key("7.1"): False}))
    current = write(tmp_path / "b.json", report({key("4.4"): False, key("7.1"): False}))
    result = runner.invoke(app, ["eval", "diff", str(previous), str(current)])
    assert result.exit_code == 1, result.output
    assert key("4.4") in result.output
    assert key("7.1") not in result.output


def test_eval_diff_exits_0_without_a_regression(tmp_path: Path) -> None:
    previous = write(tmp_path / "a.json", report({key("4.4"): False}))
    current = write(tmp_path / "b.json", report({key("4.4"): True}))
    result = runner.invoke(app, ["eval", "diff", str(previous), str(current)])
    assert result.exit_code == 0, result.output
