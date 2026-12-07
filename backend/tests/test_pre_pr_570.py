"""MKC-570 (lane G, ruling G-570-1, issue #570 scope 3), red tests: the local gate.

- `scripts/check_pre_pr.py` requires the gate to run the selector (`select_tests.py`) and to
  keep `PRE_PR_FULL` (the switch to the full suite); it no longer asks for CI's exact
  full pytest line as the gate's only test step.
- `scripts/pre_pr.sh` runs the selected tests: it calls the selector through `python3`
  (`python3 scripts/select_tests.py ...`, with the gate's BASE), runs `uv run pytest` on the
  selected paths, runs no pytest when none is selected, and the full `uv run pytest -v`
  when the selector says `ALL`, prints nothing or fails, or when `PRE_PR_FULL=1`. Its output
  carries the selector's summary line (`select_tests: ...`: the count and the reason).
- The `tests/test_pre_pr.py` trap: a `PRE_PR_FULL=1` in the environment of the test run made
  its docs-only tests fail (the gate under test inherited it). It must pass now.

Gate runs use stub `uv`, `npx` and `bash` (from `tests/test_pre_pr.py`) and a `python3` stub
that runs the real selector and logs every other call. `PRE_PR_FULL` is set explicitly in
every run here, so the environment of the test run never leaks in.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_pre_pr import BASH, STUB, _run_gate_in, needs_bash

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "scripts" / "pre_pr.sh"
SELECTOR = ROOT / "scripts" / "select_tests.py"
sys.path.insert(0, str(ROOT / "scripts"))
import check_pre_pr  # noqa: E402

SUMMARY = re.compile(r"select_tests: selected (\d+) test modules?\b")

# POSIX sh: log the call; run the real selector, every other python3 call is a no-op.
PY_STUB = """#!/bin/sh
echo "python3 $*" >> "$STUB_LOG"
case "$*" in
  *select_tests.py*)
    p="$REAL_PY"
    case "$p" in [A-Za-z]:*) p="$(cygpath -u "$p")" ;; esac
    exec "$p" "$@" ;;
esac
exit 0
"""


# --- check_pre_pr.py ---------------------------------------------------------------------


def _check(tmp_path: Path, gate: str) -> list[str]:
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / ".github" / "workflows" / "ci.yml", tmp_path / ".github" / "workflows")
    (tmp_path / "scripts" / "pre_pr.sh").write_text(gate, encoding="utf-8")
    return check_pre_pr.problems(tmp_path)


def test_the_head_gate_runs_the_selector() -> None:
    assert "select_tests.py" in GATE.read_text(encoding="utf-8")


def test_a_gate_without_the_selector_is_refused(tmp_path: Path) -> None:
    lines = GATE.read_text(encoding="utf-8").splitlines(keepends=True)
    gate = "".join(line for line in lines if "select_tests" not in line)
    found = _check(tmp_path, gate)
    assert [p for p in found if "select_tests" in p], found


def test_a_gate_without_the_full_switch_is_refused(tmp_path: Path) -> None:
    gate = GATE.read_text(encoding="utf-8").replace("PRE_PR_FULL", "PRE_PR_WHOLE")
    found = _check(tmp_path, gate)
    assert [p for p in found if "PRE_PR_FULL" in p], found


def test_the_head_gate_passes_its_check() -> None:
    assert check_pre_pr.problems(ROOT) == []


# --- the gate ----------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")


@pytest.fixture
def stubs(tmp_path: Path) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("uv", "npx", "bash"):
        (bin_dir / name).write_text(STUB.format(name=name), encoding="utf-8", newline="\n")
    (bin_dir / "python3").write_text(PY_STUB, encoding="utf-8", newline="\n")
    for path in bin_dir.iterdir():
        path.chmod(0o755)
    return bin_dir


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """`main` (also as `origin/main`) and a branch `mkc-1-x`; the gate and selector copied in."""
    assert SELECTOR.is_file(), "scripts/select_tests.py is missing"
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "commit.gpgsign", "false")
    (root / "scripts").mkdir()
    shutil.copy(GATE, root / "scripts" / "pre_pr.sh")
    shutil.copy(SELECTOR, root / "scripts" / "select_tests.py")
    _write(
        root,
        {
            "README.md": "# Readme\n",
            "backend/pyproject.toml": "[project]\nname = 'x'\n",
            "backend/src/mkc/__init__.py": "",
            "backend/src/mkc/leaf.py": "x = 1\n",
            "backend/src/mkc/other.py": "y = 2\n",
            "backend/tests/__init__.py": "",
            "backend/tests/test_leaf.py": "from mkc.leaf import x\n",
            "backend/tests/test_other.py": "from mkc.other import y\n",
        },
    )
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(root, "checkout", "-q", "-b", "mkc-1-x")
    return root


def _change(repo: Path, rel: str, text: str) -> None:
    _write(repo, {rel: text})
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "MKC-1: change")


def _gate(repo: Path, stubs: Path, full: str = "0") -> tuple[int, str, list[str]]:
    return _run_gate_in(
        repo, repo / "scripts" / "pre_pr.sh", stubs, PRE_PR_FULL=full, REAL_PY=sys.executable
    )


def _pytest_calls(calls: list[str]) -> list[str]:
    return [c for c in calls if c.startswith("uv run pytest")]


@needs_bash
def test_a_leaf_change_runs_only_its_tests(repo: Path, stubs: Path) -> None:
    _change(repo, "backend/src/mkc/leaf.py", "x = 2\n")
    code, out, calls = _gate(repo, stubs)
    assert code == 0, out
    runs = _pytest_calls(calls)
    assert runs and "uv run pytest -v" not in runs, calls
    assert any("tests/test_leaf.py" in c for c in runs), runs
    assert not any("tests/test_other.py" in c for c in runs), runs
    match = SUMMARY.search(out)
    assert match and match.group(1) == "1", out


@needs_bash
def test_pre_pr_full_forces_the_whole_suite(repo: Path, stubs: Path) -> None:
    _change(repo, "backend/src/mkc/leaf.py", "x = 2\n")
    code, out, calls = _gate(repo, stubs, full="1")
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


@needs_bash
def test_a_docs_only_change_runs_no_tests(repo: Path, stubs: Path) -> None:
    _change(repo, "README.md", "# Readme\nMore.\n")
    code, out, calls = _gate(repo, stubs)
    assert code == 0, out
    assert _pytest_calls(calls) == [], calls
    match = SUMMARY.search(out)
    assert match and match.group(1) == "0", out


@needs_bash
def test_a_shared_file_runs_the_whole_suite(repo: Path, stubs: Path) -> None:
    _change(repo, "backend/pyproject.toml", "[project]\nname = 'y'\n")
    code, out, calls = _gate(repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls
    assert "select_tests: full suite: " in out, out


@needs_bash
def test_a_selector_that_prints_nothing_runs_the_whole_suite(repo: Path, stubs: Path) -> None:
    """Guard: a broken or stubbed selector never reads as "no tests"."""
    (stubs / "python3").write_text(STUB.format(name="python3"), encoding="utf-8", newline="\n")
    _change(repo, "backend/src/mkc/leaf.py", "x = 2\n")
    code, out, calls = _gate(repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


# --- the PRE_PR_FULL trap in tests/test_pre_pr.py ----------------------------------------


@needs_bash
def test_test_pre_pr_passes_with_pre_pr_full_in_the_environment() -> None:
    assert BASH is not None
    env = {**os.environ, "PRE_PR_FULL": "1"}
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_pre_pr.py",
            "-k",
            "docs_only",
            "-q",
            "-p",
            "no:cacheprovider",
        ],
        cwd=ROOT / "backend",
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert re.search(r"\b\d+ passed\b", done.stdout), done.stdout[-2000:]
