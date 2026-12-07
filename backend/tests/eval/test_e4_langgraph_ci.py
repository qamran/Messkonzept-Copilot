"""MKC-55 (ruling A-55-8): CI's `backend` job runs tier B, the tests that need LangGraph, with
the extra's pin as an ephemeral overlay (`uv run --with`), never a `uv sync --extra`; the gate
runs the same line (`scripts/check_pre_pr.py`). Tier A: no package needed.
"""

import re
import sys
import tomllib
from pathlib import Path

from tests.eval.langgraph_arm import EXTRA, REQUIRE_ENV

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
TIER_B = (
    "tests/eval/test_e4_langgraph_arm.py",
    "tests/eval/test_e4_langgraph_e4.py",
    "tests/eval/test_e4_langgraph_mutation_gaps.py",
)

sys.path.insert(0, str(ROOT / "scripts"))
import check_pre_pr  # noqa: E402


def _pin() -> str:
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    (pin,) = [r for r in project["project"]["optional-dependencies"][EXTRA]
              if r.startswith("langgraph==")]  # fmt: skip
    return pin


def _tier_b_line() -> str:
    return f"{REQUIRE_ENV}=1 uv run --with {_pin()} pytest {' '.join(TIER_B)} -q"


def _backend_commands() -> list[str]:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    return check_pre_pr.run_commands(check_pre_pr.job_block(workflow, "backend"))


def test_ci_runs_tier_b_with_the_extras_pin() -> None:
    commands = _backend_commands()
    assert _tier_b_line() in commands, commands
    assert commands.index(_tier_b_line()) > commands.index("uv run pytest -v")


def test_the_gate_runs_the_same_line() -> None:
    gate = (ROOT / "scripts" / "pre_pr.sh").read_text(encoding="utf-8").splitlines()
    assert _tier_b_line() in {line.strip() for line in gate}


def test_the_tier_b_summary_is_not_the_gates_pytest_line() -> None:
    """`-q` ends with `N passed in Xs`, never `=== N passed ... ===`, so the gate's pytest
    line (the green marker's grep in `pre_pr.sh`, `pr_docs_report.PYTEST`) stays the full
    suite's."""
    import pr_docs_report

    gate = (ROOT / "scripts" / "pre_pr.sh").read_text(encoding="utf-8")
    (marker,) = re.findall(r"grep -E '([^']+)' \"\$LOG\"", gate)
    assert _tier_b_line().endswith(" -q")
    for quiet in ("14 passed in 8.15s", "1 failed, 13 passed in 9.02s"):
        assert pr_docs_report.pytest_counts(quiet) == []
        assert not re.match(marker, quiet)
    assert pr_docs_report.pytest_counts("=== 14 passed in 8.15s ===") == ["14 passed"]
