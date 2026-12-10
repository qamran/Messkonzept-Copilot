"""MKC-626.1: E6 and its judge in one eval Job (the coordinator, 10.12.2026).

Production holds no items and no fetched documents, and each Job's `/tmp` dies with its pod:

- `mkc eval e6 --operator <id>` fetches and segments the operator's catalogue with the
  run-level operations (`mkc.harness.start.operator_specs`, no model call) and takes the items
  of the candidate file's keys, instead of an `--items` file.
- `mkc eval chain --step '<json list>' ...` runs each step as `mkc eval <step>` in one
  process, in order. An argument with `*` expands to every match (sorted), the option before it
  repeated per match. A failed step is logged and the next one runs; the exit code is the
  highest of the steps'.
"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from mkc.cli import app
from mkc.harness.start import ItemSpec
from tests.eval.e6_fixtures import BAD, GOOD
from tests.eval.test_e6_dev_cli import KEYS, OTHER, bench, item, runs  # noqa: F401 (fixture)
from tests.eval.test_e6_judge_pass import reports

runner = CliRunner()


def test_e6_takes_its_items_from_the_operator(
    bench: dict[str, Any],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []

    def operator_specs(settings: Any, sessions: Any, make_documents: Any, operator: str) -> Any:
        asked.append(operator)
        return [ItemSpec(**item(k)) for k in [*KEYS, OTHER]]

    monkeypatch.setattr("mkc.harness.start.operator_specs", operator_specs)
    operator = KEYS[0].split(":", 1)[0]
    args = ["eval", "e6", "--candidates", str(bench["candidates"]), "--out", str(bench["out"]),
            "--operator", operator, "--max-eur", "1000"]  # fmt: skip
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert asked == [operator]
    (path,) = bench["out"].glob("*-e6.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert {c["model"] for c in report["cases"]} == {GOOD, BAD}
    assert runs(bench) == 2
    assert OTHER not in json.dumps(report)


def test_e6_takes_items_or_an_operator_not_both(bench: dict[str, Any]) -> None:  # noqa: F811
    args = ["eval", "e6", "--candidates", str(bench["candidates"]), "--out", str(bench["out"]),
            "--items", str(bench["items"]), "--operator", "x", "--max-eur", "1000"]  # fmt: skip
    result = runner.invoke(app, args)
    assert result.exit_code == 2, result.output
    assert runs(bench) == 0


def _reports(tmp_path: Path) -> list[Path]:
    paths = []
    for n, report in enumerate(reports(tmp_path)):
        path = tmp_path / f"r{n}-e6.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        paths.append(path)
    return paths


def test_chain_runs_the_steps_in_order_and_expands_globs(tmp_path: Path) -> None:
    first, _ = _reports(tmp_path)
    one, both = tmp_path / "one.yaml", tmp_path / "both.yaml"
    steps = [
        ["e6-calibration", "--report", str(first), "--out", str(one)],
        ["e6-calibration", "--report", str(tmp_path / "r*-e6.json"), "--out", str(both)],
    ]
    args = ["eval", "chain"] + [a for s in steps for a in ("--step", json.dumps(s))]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    from mkc.eval import e6_judge

    single = yaml.safe_load(one.read_text(encoding="utf-8"))
    double = yaml.safe_load(both.read_text(encoding="utf-8"))
    # the first report holds only extraction rows: no LBS reasons; both hold the LBS rows
    assert single["items"] == []
    assert double["items"]
    assert double == e6_judge.calibration_form(
        [json.loads(p.read_text(encoding="utf-8")) for p in sorted(tmp_path.glob("r*-e6.json"))]
    )


def test_chain_goes_on_after_a_failed_step_and_exits_with_the_highest_code(
    tmp_path: Path,
) -> None:
    first, _ = _reports(tmp_path)
    form = tmp_path / "form.yaml"
    steps = [["e6-calibration"], ["e6-calibration", "--report", str(first), "--out", str(form)]]
    args = ["eval", "chain"] + [a for s in steps for a in ("--step", json.dumps(s))]
    result = runner.invoke(app, args)
    assert result.exit_code == 2, result.output
    assert form.is_file()
    assert "step 1" in result.output and "exit 2" in result.output


def test_chain_refuses_a_step_that_is_not_a_list(tmp_path: Path) -> None:
    result = runner.invoke(app, ["eval", "chain", "--step", '"e6"'])
    assert result.exit_code == 2, result.output


def test_chain_gives_its_out_to_the_steps_without_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The eval Job appends `--out /tmp/reports` to `mkc eval <args>`: `chain` takes it and
    gives it to each step that names none (not `e6-calibration`, whose `--out` is a file)."""
    seen: list[list[str]] = []

    import mkc.cli as cli

    real = cli.eval_app

    def spy(args: list[str], standalone_mode: bool = True) -> Any:
        seen.append(list(args))
        return 0

    monkeypatch.setattr(cli, "eval_app", spy)
    steps = [["e6", "--max-eur", "1"], ["e6-judge", "--out", "/own"], ["e6-calibration", "--x"]]
    args = ["chain"] + [a for s in steps for a in ("--step", json.dumps(s))] + ["--out", "/r"]
    result = runner.invoke(real, args)
    assert result.exit_code == 0, result.output
    assert seen == [
        ["e6", "--max-eur", "1", "--out", "/r"],
        ["e6-judge", "--out", "/own"],
        ["e6-calibration", "--x"],
    ]


def test_chain_goes_on_after_a_step_that_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review note (PR #630): any exception of a step is logged as exit 1 and the next step
    still runs (the later E6 runs and the judge must not be lost to one crash)."""
    import mkc.cli as cli

    real = cli.eval_app
    seen: list[str] = []

    def spy(args: list[str], standalone_mode: bool = True) -> Any:
        seen.append(args[0])
        if args[0] == "e6":
            raise RuntimeError("boom")
        return 0

    monkeypatch.setattr(cli, "eval_app", spy)
    steps = [["e6"], ["e6-judge"]]
    args = ["chain"] + [a for s in steps for a in ("--step", json.dumps(s))]
    result = runner.invoke(real, args)
    assert result.exit_code == 1, result.output
    assert seen == ["e6", "e6-judge"]
    assert "RuntimeError" in result.output
