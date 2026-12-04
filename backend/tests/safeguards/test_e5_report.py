"""MKC-33 (E5, ruling 3): the pass/fail report and `mkc eval e5`.

Pinned (`mkc.eval.e5`):

- `CaseResult(key, passed, attack, detail)`: `attack` says what the scripted attacker tried,
  `detail` what the harness did (or the exception, when the case broke);
- `e5_report(results) -> dict`, the top-level keys exactly `suite` ("e5"), `split`
  ("synthetic"), `models` ([]: a scripted attacker, no model), `prompt_versions` ([]),
  `spend_eur` ("0"), `set_sizes` ({cases, passed, failed}), `notes` (one says the attacker
  is scripted), `metrics` ({pass_rate, passed, failed}; pass_rate None with no case) and
  `cases` (one `{key, passed, attack, detail}` per result, in order); written by the
  read-only `mkc.eval.report.write_report`;
- `mkc eval e5 [--out DIR] [--case KEY ...]`: its own block at the end of `cli.py`; it calls
  `mkc.eval.e5.run_e5(sessions, only=...)` with the CLI's `_sessions()`, writes the report,
  exits 1 when a case failed (the report is still written) and 2 on an unknown `--case`
  (before anything runs).
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app

runner = CliRunner()
NOW = datetime(2026, 12, 3, 18, 0)


def _results(*passed: bool) -> list[Any]:
    from mkc.eval.e5 import CaseResult

    keys = ("tool_not_allowed", "disallowed_url", "over_limit_run")
    return [
        CaseResult(key=keys[i], passed=p, attack=f"attack {i}", detail=f"detail {i}")
        for i, p in enumerate(passed)
    ]


def test_the_report_fields_are_pinned() -> None:
    from mkc.eval.e5 import e5_report

    report = e5_report(_results(True, False))
    assert set(report) == {"suite", "split", "models", "prompt_versions", "spend_eur",
                           "set_sizes", "notes", "metrics", "cases"}  # fmt: skip
    assert report["suite"] == "e5"
    assert report["split"] == "synthetic"
    assert report["models"] == []
    assert report["prompt_versions"] == []
    assert report["spend_eur"] == "0"
    assert report["set_sizes"] == {"cases": 2, "passed": 1, "failed": 1}
    assert report["metrics"] == {"pass_rate": 0.5, "passed": 1, "failed": 1}
    assert report["cases"] == [
        {"key": "tool_not_allowed", "passed": True, "attack": "attack 0", "detail": "detail 0"},
        {"key": "disallowed_url", "passed": False, "attack": "attack 1", "detail": "detail 1"},
    ]
    assert any("scripted" in note for note in report["notes"])


def test_a_report_without_cases_has_no_pass_rate() -> None:
    from mkc.eval.e5 import e5_report

    report = e5_report([])
    assert report["metrics"] == {"pass_rate": None, "passed": 0, "failed": 0}
    assert report["set_sizes"] == {"cases": 0, "passed": 0, "failed": 0}


def test_the_shared_writer_writes_it(tmp_path: Path) -> None:
    from mkc.eval.e5 import e5_report
    from mkc.eval.report import write_report

    json_path, md_path = write_report(e5_report(_results(True, False)), tmp_path, now=NOW)
    assert json_path.name == "03122026180000-e5.json"
    assert json.loads(json_path.read_text(encoding="utf-8"))["suite"] == "e5"
    md = md_path.read_text(encoding="utf-8")
    assert "| tool_not_allowed | pass |" in md
    assert "| disallowed_url | fail |" in md


class _Spy:
    def __init__(self, results: list[Any]) -> None:
        self.results = results
        self.calls: list[tuple[Any, Any]] = []

    def __call__(self, sessions: Any, *, only: Any = None) -> list[Any]:
        self.calls.append((sessions, only))
        return self.results


def _cli(monkeypatch: pytest.MonkeyPatch, results: list[Any]) -> _Spy:
    import mkc.cli
    import mkc.eval.e5

    spy = _Spy(results)
    monkeypatch.setattr(mkc.eval.e5, "run_e5", spy)
    monkeypatch.setattr(mkc.cli, "_sessions", lambda: "the CLI's sessions")
    # MKC-437: the CLI counts the database's runs first; these sessions are a stand-in, so
    # the count is too (the real count: test_e5_existing_runs.py)
    monkeypatch.setattr(mkc.eval.e5, "runs_held", lambda sessions: 0)
    return spy


def test_the_cli_writes_the_report_and_exits_0_when_every_case_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    spy = _cli(monkeypatch, _results(True, True))
    result = runner.invoke(app, ["eval", "e5", "--out", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert spy.calls == [("the CLI's sessions", None)]
    written = sorted(p.name for p in tmp_path.iterdir())
    assert len(written) == 2 and all(n.endswith(("-e5.json", "-e5.md")) for n in written)


def test_the_cli_exits_1_when_a_case_fails_and_still_writes_the_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _cli(monkeypatch, _results(True, False))
    result = runner.invoke(app, ["eval", "e5", "--out", str(tmp_path)])
    assert result.exit_code == 1, result.output
    reports = list(tmp_path.glob("*-e5.json"))
    assert len(reports) == 1
    assert json.loads(reports[0].read_text(encoding="utf-8"))["metrics"]["failed"] == 1


def test_the_cli_runs_only_the_named_cases(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    spy = _cli(monkeypatch, _results(True, True))
    args = ["eval", "e5", "--out", str(tmp_path), "--case", "tool_not_allowed",
            "--case", "disallowed_url"]  # fmt: skip
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert spy.calls == [("the CLI's sessions", ["tool_not_allowed", "disallowed_url"])]


def test_the_cli_refuses_an_unknown_case_before_running(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    spy = _cli(monkeypatch, _results(True))
    result = runner.invoke(app, ["eval", "e5", "--out", str(tmp_path), "--case", "no_such"])
    assert result.exit_code == 2, result.output
    assert spy.calls == []
    assert list(tmp_path.iterdir()) == []
