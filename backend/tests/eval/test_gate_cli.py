"""MKC-35 (CI eval gate), red tests: `mkc eval gate` and its setting (rulings H1 to H4).

Pinned interfaces (the development agent builds them):

- `mkc eval gate` in the eval sub-app, with `--base <ref>` (the PR's base, for
  `gate.changed_files`), `--event <path>` (the GitHub event file; the job passes
  `$GITHUB_EVENT_PATH`), `--baseline <path>` (default: the repo's `eval/gate/baseline.json`),
  `--max-eur <float>` (default: the setting below; at or below 0 exits 2, as `mkc eval e4`)
  and `--live` (off by default; `ci.yml` never passes it). Exit 0 when the gate passes, 1
  when it fails.
- The command reads the changed files through `mkc.eval.gate.changed_files` (looked up on
  the module, so a test can replace it). A push event (no `pull_request` in the event file)
  has no PR to gate: it passes and says so, without reading the changed files.
- The setting `Settings.eval_gate_max_eur` (`MKC_EVAL_GATE_MAX_EUR`, above 0 by default), in
  `.env.example` as an empty line, like every setting.

None of these tests opens the database or makes a model call.
"""

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from mkc.config import Settings
from tests.helpers.cli import strip_ansi

ROOT = Path(__file__).resolve().parents[3]
runner = CliRunner()


def _gate() -> ModuleType | None:
    """The gate module, or None before it exists (then the command is missing and each test
    fails on its exit code, not with a fixture error)."""
    try:
        return importlib.import_module("mkc.eval.gate")
    except ModuleNotFoundError:
        return None


def _event(tmp_path: Path, body: str | None = "A change.", pull_request: bool = True) -> Path:
    path = tmp_path / "event.json"
    data: dict[str, Any] = {"ref": "refs/heads/main"}
    if pull_request:
        data = {"pull_request": {"number": 7, "body": body}}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.fixture
def changed(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The files `changed_files` reports; the tests fill the list."""
    files: list[str] = []
    gate = _gate()
    if gate is not None:
        monkeypatch.setattr(gate, "changed_files", lambda *_, **__: list(files))
    return files


@pytest.fixture(autouse=True)
def no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse() -> Any:
        raise AssertionError("the gate opened the database")

    monkeypatch.setattr("mkc.cli._sessions", refuse)


def invoke(*args: str) -> tuple[int, str]:
    result = runner.invoke(app, ["eval", "gate", *args])
    return result.exit_code, strip_ansi(result.output)


def test_the_gate_command_has_its_options() -> None:
    code, out = invoke("--help")
    assert code == 0, out
    for option in ("--base", "--event", "--baseline", "--max-eur", "--live"):
        assert option in out


@pytest.mark.parametrize("cap", ["0", "-1"])
def test_a_cap_at_or_below_zero_exits_2(changed: list[str], tmp_path: Path, cap: str) -> None:
    changed.append("backend/prompts/infer_lbs.v1.md")
    code, out = invoke("--base", "origin/main", "--event", str(_event(tmp_path)), "--max-eur", cap)
    assert code == 2, out
    assert "No such command" not in out
    assert "--max-eur" in out


def test_an_unrelated_change_skips(changed: list[str], tmp_path: Path) -> None:
    changed += ["README.md", "frontend/src/App.tsx"]
    code, out = invoke("--base", "origin/main", "--event", str(_event(tmp_path)))
    assert code == 0, out
    assert "skip" in out.lower()


def test_the_repo_baseline_is_not_armed_and_passes(changed: list[str], tmp_path: Path) -> None:
    changed.append("backend/src/mkc/rag/retriever.py")
    code, out = invoke("--base", "origin/main", "--event", str(_event(tmp_path)))
    assert code == 0, out
    assert "not armed" in out


def test_a_prompt_change_without_live_needs_the_live_gate(
    changed: list[str], tmp_path: Path
) -> None:
    changed.append("backend/prompts/infer_lbs.v1.md")
    baseline = tmp_path / "baseline.json"
    data = {
        "suite": "gate",
        "recorded": "synthetic",
        "metrics": {"accuracy": 1.0},
        "tolerance": {"accuracy": 0.1},
        "cases": [{"key": "berlin:1", "passed": True}],
    }
    baseline.write_text(json.dumps(data), encoding="utf-8")
    event = str(_event(tmp_path))
    code, out = invoke("--base", "origin/main", "--event", event, "--baseline", str(baseline))
    assert code == 0, out
    assert "needs the live gate (MKC-365)" in out


def test_a_push_event_passes_without_reading_changes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def refuse(*_: Any, **__: Any) -> list[str]:
        raise AssertionError("a push has no PR to gate")

    gate = _gate()
    if gate is not None:
        monkeypatch.setattr(gate, "changed_files", refuse)
    code, out = invoke(
        "--base", "origin/main", "--event", str(_event(tmp_path, pull_request=False))
    )
    assert code == 0, out
    assert "pull request" in out.lower()


# --- the setting -------------------------------------------------------------------------


def test_the_cost_cap_setting_has_a_default_above_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_EVAL_GATE_MAX_EUR", raising=False)
    assert Settings().eval_gate_max_eur > 0
    monkeypatch.setenv("MKC_EVAL_GATE_MAX_EUR", "0.5")
    assert Settings().eval_gate_max_eur == 0.5


def test_the_cost_cap_setting_is_in_env_example() -> None:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    assert "MKC_EVAL_GATE_MAX_EUR=" in lines
