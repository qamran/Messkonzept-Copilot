"""MKC-35 (CI eval gate), red tests: `mkc eval gate` hands its inputs to `run_gate` and its
exit code follows the result, so the job can go red.

Pinned interface (with `test_gate_cli.py`): the command looks up `gate.changed_files` and
`gate.run_gate` on the module `mkc.eval.gate`, so a test can replace both. It passes
`run_gate` the changed files (read with the `--base` ref), the PR body of the event file,
`live` (`--live`, off by default) and `max_eur` (`--max-eur`, else the setting
`MKC_EVAL_GATE_MAX_EUR`). It prints the result's `lines` and exits 1 when `passed` is False,
0 when it is True. It opens the database only inside `evaluate` or `client_for`, never before
`run_gate` decides to run the eval.
"""

import importlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from tests.helpers.cli import strip_ansi

runner = CliRunner()
BODY = "## Accepted changes\n\n- `berlin:2` the table changed\n"
CHANGED = ["backend/src/mkc/rag/retriever.py", "README.md"]


@dataclass
class Result:
    passed: bool
    ran: bool = True
    mode: str | None = "replay"
    spend_eur: float = 0.0
    lines: list[str] = field(default_factory=list)


@dataclass
class Spy:
    result: Result
    bases: list[Any] = field(default_factory=list)
    runs: list[dict[str, Any]] = field(default_factory=list)


def _gate() -> ModuleType | None:
    try:
        return importlib.import_module("mkc.eval.gate")
    except ModuleNotFoundError:
        return None  # the command is missing too: each test fails on its exit code


@pytest.fixture(autouse=True)
def no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse() -> Any:
        raise AssertionError("the gate opened the database before run_gate")

    monkeypatch.setattr("mkc.cli._sessions", refuse)


@pytest.fixture
def spy(monkeypatch: pytest.MonkeyPatch) -> Spy:
    found = Spy(Result(passed=True, lines=["gate: the spy passed"]))

    def changed_files(*args: Any, **kwargs: Any) -> list[str]:
        found.bases.append(args[0] if args else kwargs.get("base"))
        return list(CHANGED)

    def run_gate(changed: Any, **kwargs: Any) -> Result:
        found.runs.append({"changed": list(changed), **kwargs})
        return found.result

    gate = _gate()
    if gate is not None:
        monkeypatch.setattr(gate, "changed_files", changed_files)
        monkeypatch.setattr(gate, "run_gate", run_gate)
    return found


def invoke(tmp_path: Path, *args: str) -> tuple[int, str]:
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7, "body": BODY}}), encoding="utf-8")
    result = runner.invoke(
        app, ["eval", "gate", "--base", "origin/main", "--event", str(event), *args]
    )
    return result.exit_code, strip_ansi(result.output)


def test_a_failed_gate_exits_1_and_prints_its_lines(spy: Spy, tmp_path: Path) -> None:
    spy.result = Result(passed=False, lines=["gate: berlin:2 passed before and fails now"])
    code, out = invoke(tmp_path)
    assert code == 1, out
    assert "berlin:2 passed before and fails now" in out


def test_a_passed_gate_exits_0_and_prints_its_lines(spy: Spy, tmp_path: Path) -> None:
    code, out = invoke(tmp_path)
    assert code == 0, out
    assert "the spy passed" in out


def test_the_command_hands_its_inputs_to_run_gate(
    spy: Spy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MKC_EVAL_GATE_MAX_EUR", "0.75")
    code, out = invoke(tmp_path)
    assert code == 0, out
    assert spy.bases == ["origin/main"]
    assert len(spy.runs) == 1
    run = spy.runs[0]
    assert run["changed"] == CHANGED
    assert run["pr_body"] == BODY
    assert run["live"] is False
    assert run["max_eur"] == pytest.approx(0.75)
    assert callable(run["evaluate"]) and callable(run["client_for"])
    assert run["baseline"] is not None


def test_the_flags_reach_run_gate(spy: Spy, tmp_path: Path) -> None:
    code, out = invoke(tmp_path, "--live", "--max-eur", "0.3")
    assert code == 0, out
    assert spy.runs and spy.runs[0]["live"] is True
    assert spy.runs[0]["max_eur"] == pytest.approx(0.3)
