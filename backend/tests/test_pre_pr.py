"""MKC-168.1: the pre-PR gate (`scripts/pre_pr.sh`) fails when any CI step fails.

The gate runs with stub `uv`, `npx`, `python3` and `bash` on the PATH, so the real suite does
not run inside itself. One case passes `uv run ruff format --check .` through to the real uv
with a mis-formatted probe file in backend/.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "scripts" / "pre_pr.sh"
CI_REPORT = "python3 scripts/pr_docs_report.py --base origin/main"  # MKC-305

sys.path.insert(0, str(ROOT / "scripts"))
import check_pre_pr  # noqa: E402


def _git_bash(git: str | None) -> str | None:
    """Git for Windows' bin/bash.exe from its git.exe (cmd/ or mingw64/bin/), never WSL's."""
    if not git:
        return None
    for parent in Path(git).resolve().parents[:3]:
        candidate = parent / "bin" / "bash.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def _bash() -> str | None:
    return _git_bash(shutil.which("git")) if os.name == "nt" else shutil.which("bash")


BASH = _bash()


@pytest.mark.parametrize("git", ["cmd/git.exe", "mingw64/bin/git.exe"])
def test_git_bash_is_found_from_either_git(tmp_path: Path, git: str) -> None:
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "bash.exe").write_bytes(b"")
    (tmp_path / git).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / git).write_bytes(b"")
    assert _git_bash(str(tmp_path / git)) == str((tmp_path / "bin" / "bash.exe").resolve())


needs_bash = pytest.mark.skipif(BASH is None, reason="no POSIX bash (Git Bash on Windows)")

# POSIX sh, so the `bash` stub does not find itself through `env bash`.
STUB = """#!/bin/sh
call="{name} $*"
echo "$call" >> "$STUB_LOG"
if [ -n "${{STUB_FAIL:-}}" ]; then
  case "$call" in *"$STUB_FAIL"*) exit 1 ;; esac
fi
if [ -n "${{STUB_PYTEST:-}}" ] && [ "$call" = "uv run pytest -v" ]; then
  echo "$STUB_PYTEST"
fi
if [ -n "${{REAL_UV:-}}" ] && [ "$call" = "uv run ruff format --check ." ]; then
  exec "$REAL_UV" "$@"
fi
exit 0
"""


@pytest.fixture
def stubs(tmp_path: Path) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("uv", "npx", "python3", "bash"):
        path = bin_dir / name
        path.write_text(STUB.format(name=name), encoding="utf-8", newline="\n")
        path.chmod(0o755)
    return bin_dir


def _run_gate(stubs: Path, **env: str) -> tuple[int, str, list[str]]:
    return _run_gate_in(ROOT, GATE, stubs, **env)


def _run_gate_in(cwd: Path, gate: Path, stubs: Path, **env: str) -> tuple[int, str, list[str]]:
    assert BASH is not None
    log = stubs.parent / "stub.log"
    full_env = {
        **os.environ,
        "STUB_LOG": str(log),
        "STUB_DIR": str(stubs),
        "PRE_PR_SKIP_COMMITS": "1",
        # MKC-309.1: the stubbed gate never writes the real gate log under .cache/
        "PRE_PR_LOG": str(stubs.parent / "gate.log"),
        # MKC-570: a PRE_PR_FULL=1 in the test run's own environment never reaches the gate
        # under test (it made the docs-only cases run in full); a case sets it on purpose.
        "PRE_PR_FULL": "0",
        **env,
    }
    # The stubs go first on the PATH inside the shell: Git for Windows' bash.exe launcher
    # puts /usr/bin (with the real bash) ahead of the PATH it was given.
    prepend = (
        'd="$STUB_DIR"; '
        'case "$d" in [A-Za-z]:*) d="$(cygpath -u "$d")" ;; esac; '
        'PATH="$d:$PATH"; export PATH; exec "$BASH" "$0"'
    )
    if log.exists():
        log.unlink()  # each run's calls only
    done = subprocess.run(
        [BASH, "-c", prepend, str(gate)],
        cwd=cwd,
        env=full_env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return done.returncode, done.stdout + done.stderr, calls


@needs_bash
def test_gate_passes_when_every_step_passes(stubs: Path) -> None:
    code, out, calls = _run_gate(stubs)
    assert code == 0, out
    for expected in (
        "uv sync --locked",
        "uv run ruff check .",
        "uv run ruff format --check .",
        "uv run mypy",
        "uv run pytest -v",
        "bash scripts/test_mkc_deploy.sh",
        "bash scripts/test_cd_deploy.sh",
    ):
        assert expected in calls, (expected, calls)
    assert any(c.startswith("npx --yes markdownlint-cli2@0.18.1") for c in calls), calls
    assert any(c.startswith("python3 scripts/check_") for c in calls), calls
    report = [c for c in calls if c.startswith("python3 scripts/pr_docs_report.py")]
    assert report, calls
    assert "--gate-log" in report[0] and str(stubs.parent / "gate.log") in report[0], report


@needs_bash
def test_gate_keeps_its_output_in_the_gate_log(stubs: Path) -> None:
    """MKC-309.1: the report reads the pytest counts from this log."""
    code, out, _ = _run_gate(stubs)
    assert code == 0, out
    log = (stubs.parent / "gate.log").read_text(encoding="utf-8")
    assert "== backend: pytest" in log
    assert "-- ok: docs: check scripts" in log


@needs_bash
def test_gate_passes_pr_body_to_the_report_as_body(stubs: Path) -> None:
    """MKC-334 (2): `PR_BODY` reaches `pr_docs_report.py` as `--body`, a path with spaces kept."""
    body = stubs.parent / "draft body" / "pr body.md"
    body.parent.mkdir()
    body.write_text("Closes #1\n", encoding="utf-8")
    code, out, calls = _run_gate(stubs, PR_BODY=str(body))
    assert code == 0, out
    report = [c for c in calls if c.startswith(f"{CI_REPORT} --gate-log")]
    assert len(report) == 1, calls
    assert f"--body {body}" in report[0], report
    # MKC-305: the gate also runs CI's report step as CI runs it, never with the body.
    assert calls.count(CI_REPORT) == 1, calls


@needs_bash
def test_gate_without_pr_body_passes_no_body(stubs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PR_BODY", raising=False)
    code, out, calls = _run_gate(stubs)
    assert code == 0, out
    report = [c for c in calls if c.startswith("python3 scripts/pr_docs_report.py")]
    assert len(report) == 2, calls  # the gate's own call, then CI's step (MKC-305)
    assert all("--body" not in c for c in report), report
    assert report[1] == CI_REPORT, report


@needs_bash
@pytest.mark.parametrize(
    "failing",
    [
        "uv sync --locked",
        "uv run ruff check .",
        "uv run ruff format --check .",
        "uv run mypy",
        "uv run pytest -v",
        "npx --yes markdownlint-cli2",
        "python3 scripts/check_handoff.py",
        "bash scripts/test_mkc_deploy.sh",
        "bash scripts/test_cd_deploy.sh",
        "python3 scripts/pr_docs_report.py",  # MKC-309.1
    ],
)
def test_gate_fails_when_one_step_fails(stubs: Path, failing: str) -> None:
    code, out, _ = _run_gate(stubs, STUB_FAIL=failing)
    assert code != 0, out
    assert "FAILED" in out


@needs_bash
def test_gate_fails_on_a_misformatted_file(stubs: Path) -> None:
    real_uv = shutil.which("uv")
    if real_uv is None:
        pytest.skip("uv not on the PATH")
    probe = ROOT / "backend" / "_pre_pr_probe.py"
    probe.write_text("x  =  [1,2 ,3]\n", encoding="utf-8")
    try:
        code, out, _ = _run_gate(stubs, REAL_UV=real_uv)
    finally:
        probe.unlink()
    assert code != 0, out
    assert "_pre_pr_probe.py" in out


def test_check_pre_pr_reports_a_missing_ci_command(tmp_path: Path) -> None:
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / ".github" / "workflows" / "ci.yml", tmp_path / ".github" / "workflows")
    gate = GATE.read_text(encoding="utf-8").replace("uv run mypy\n", "uv run mypy src\n")
    (tmp_path / "scripts" / "pre_pr.sh").write_text(gate, encoding="utf-8")
    assert check_pre_pr.problems(tmp_path) == ["pre_pr.sh: missing CI backend command: uv run mypy"]
    assert check_pre_pr.problems(ROOT) == []


# ---- MKC-396 (3): the docs-only gate ----
#
# In a throwaway git repository with the gate copied in: the gate's ROOT is that
# repository, so its commits, working tree and untracked files are the test's own.

PYTEST_LINE = "=== 7 passed, 1 skipped in 3.21s ==="


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _commit(repo: Path, files: dict[str, str]) -> str:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "MKC-1: change")
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def gate_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / "scripts").mkdir()
    shutil.copy(GATE, repo / "scripts" / "pre_pr.sh")
    _commit(repo, {"backend/a.py": "x = 1\n", "README.md": "# Readme\n"})
    return repo


def _gate(repo: Path, stubs: Path, **env: str) -> tuple[int, str, list[str]]:
    return _run_gate_in(repo, repo / "scripts" / "pre_pr.sh", stubs, STUB_PYTEST=PYTEST_LINE, **env)


def _uv(calls: list[str]) -> list[str]:
    return [c for c in calls if c.startswith("uv ")]


def _green(stubs: Path) -> Path:
    return stubs.parent / "green.json"


@needs_bash
def test_a_green_full_gate_keeps_a_marker(gate_repo: Path, stubs: Path) -> None:
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls
    data = json.loads(_green(stubs).read_text(encoding="utf-8"))
    assert data == {"head": _git(gate_repo, "rev-parse", "HEAD"), "pytest": PYTEST_LINE}


@needs_bash
def test_a_failed_gate_keeps_no_marker(gate_repo: Path, stubs: Path) -> None:
    code, out, _ = _gate(gate_repo, stubs, STUB_FAIL="uv run mypy")
    assert code != 0, out
    assert not _green(stubs).exists()


@needs_bash
def test_a_docs_only_change_skips_the_backend_steps(gate_repo: Path, stubs: Path) -> None:
    green = _git(gate_repo, "rev-parse", "HEAD")
    assert _gate(gate_repo, stubs)[0] == 0
    _commit(gate_repo, {"README.md": "# Readme\nMore.\n", "docs/new.md": "# New\n"})
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert _uv(calls) == [], calls
    assert any(c.startswith("npx --yes markdownlint-cli2") for c in calls), calls
    report = [c for c in calls if c.startswith("python3 scripts/pr_docs_report.py")]
    assert len(report) == 2 and "--gate-log" in report[0], calls
    log = (stubs.parent / "gate.log").read_text(encoding="utf-8")
    assert f"pytest carried forward from the green gate at {green}" in log, log
    assert PYTEST_LINE in log, log
    assert "docs only" in out, out


@needs_bash
def test_a_docs_only_run_keeps_the_full_gates_marker(gate_repo: Path, stubs: Path) -> None:
    green = _git(gate_repo, "rev-parse", "HEAD")
    assert _gate(gate_repo, stubs)[0] == 0
    _commit(gate_repo, {"README.md": "# Readme\nMore.\n"})
    assert _gate(gate_repo, stubs)[0] == 0
    _commit(gate_repo, {"README.md": "# Readme\nMore and more.\n"})
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0 and _uv(calls) == [], out
    assert json.loads(_green(stubs).read_text(encoding="utf-8"))["head"] == green


@needs_bash
@pytest.mark.parametrize(
    "change",
    ["committed code", "uncommitted code", "untracked code", "forced", "not an ancestor"],
)
def test_anything_but_a_docs_only_change_runs_the_full_gate(
    gate_repo: Path, stubs: Path, change: str
) -> None:
    env: dict[str, str] = {}
    if change == "not an ancestor":
        _git(gate_repo, "checkout", "-q", "-b", "side")
        _commit(gate_repo, {"backend/a.py": "x = 2\n"})
    assert _gate(gate_repo, stubs)[0] == 0
    if change == "committed code":
        _commit(gate_repo, {"README.md": "# Readme\nMore.\n", "backend/a.py": "x = 3\n"})
    elif change == "uncommitted code":
        (gate_repo / "backend" / "a.py").write_text("x = 3\n", encoding="utf-8")
    elif change == "untracked code":
        (gate_repo / "backend" / "b.py").write_text("y = 1\n", encoding="utf-8")
    elif change == "forced":
        _commit(gate_repo, {"README.md": "# Readme\nMore.\n"})
        env["PRE_PR_FULL"] = "1"
    else:
        _git(gate_repo, "checkout", "-q", "main")
        _commit(gate_repo, {"README.md": "# Readme\nMore.\n"})
    code, out, calls = _gate(gate_repo, stubs, **env)
    assert code == 0, out
    assert "uv run pytest -v" in calls, (change, calls)
    assert "carried forward" not in (stubs.parent / "gate.log").read_text(encoding="utf-8")


# ---- PR #400 review round 1: F1 (a), F1 (b), N1, N2 ----


@needs_bash
def test_a_rename_of_code_to_markdown_runs_the_full_gate(gate_repo: Path, stubs: Path) -> None:
    """F1 (a): `git diff` with rename detection lists only the new `.md` name."""
    assert _gate(gate_repo, stubs)[0] == 0
    _git(gate_repo, "mv", "backend/a.py", "backend/a.md")
    _git(gate_repo, "commit", "-q", "-m", "MKC-1: rename")
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


@needs_bash
@pytest.mark.parametrize("dirt", ["modified", "untracked"])
def test_a_gate_on_a_dirty_tree_keeps_no_marker(gate_repo: Path, stubs: Path, dirt: str) -> None:
    """F1 (b): the pytest line was not run on the head's own tree."""
    if dirt == "modified":
        (gate_repo / "backend" / "a.py").write_text("x = 9\n", encoding="utf-8")
    else:
        (gate_repo / "backend" / "b.py").write_text("y = 1\n", encoding="utf-8")
    code, out, _ = _gate(gate_repo, stubs)
    assert code == 0, out
    assert not _green(stubs).exists()


@needs_bash
def test_a_gate_with_only_markdown_dirt_keeps_its_marker(gate_repo: Path, stubs: Path) -> None:
    (gate_repo / "notes.md").write_text("# Notes\n", encoding="utf-8")
    code, out, _ = _gate(gate_repo, stubs)
    assert code == 0, out
    assert _green(stubs).exists()


@needs_bash
def test_a_markdown_file_under_backend_runs_the_full_gate(gate_repo: Path, stubs: Path) -> None:
    """N1: `backend/prompts/*.md` are runtime prompts shipped in the image."""
    assert _gate(gate_repo, stubs)[0] == 0
    _commit(gate_repo, {"backend/prompts/extract.v1.md": "# Prompt\n"})
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


@needs_bash
def test_a_failed_docs_only_gate_keeps_the_marker(gate_repo: Path, stubs: Path) -> None:
    """N2: a markdownlint failure on a docs-only gate does not cost a full gate next time."""
    green = _git(gate_repo, "rev-parse", "HEAD")
    assert _gate(gate_repo, stubs)[0] == 0
    _commit(gate_repo, {"README.md": "# Readme\nMore.\n"})
    code, out, calls = _gate(gate_repo, stubs, STUB_FAIL="npx --yes markdownlint-cli2")
    assert code != 0 and _uv(calls) == [], out
    assert json.loads(_green(stubs).read_text(encoding="utf-8"))["head"] == green


# ---- PR #400 review round 2: F1 (a) and (b) ----


@needs_bash
def test_a_committed_code_change_hidden_in_the_tree_runs_the_full_gate(
    gate_repo: Path, stubs: Path
) -> None:
    """Round 2 F1 (a): the change list compares the marker with HEAD, not only the tree.

    MKC-402 (N11): the old `deleted` case ended restored, the same state as this one; the
    real deletions are the MKC-402 tests below.
    """
    green = _git(gate_repo, "rev-parse", "HEAD")
    assert _gate(gate_repo, stubs)[0] == 0
    _commit(gate_repo, {"backend/a.py": "x = 2\n", "README.md": "# Readme\nMore.\n"})
    _git(gate_repo, "restore", f"--source={green}", "--worktree", "--", "backend/a.py")
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


@needs_bash
def test_a_rename_of_code_outside_backend_runs_the_full_gate(gate_repo: Path, stubs: Path) -> None:
    """Round 2 F1 (b): only `--no-renames` lists the old `.py` name here."""
    _commit(gate_repo, {"scripts/tool.py": "z = 1\n"})
    assert _gate(gate_repo, stubs)[0] == 0
    _git(gate_repo, "mv", "scripts/tool.py", "scripts/tool.md")
    _git(gate_repo, "commit", "-q", "-m", "MKC-1: rename")
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


# ---- MKC-402: PR #400 round 3 review notes N10 to N12 ----


@needs_bash
def test_an_uncommitted_rename_of_code_to_markdown_runs_the_full_gate(
    gate_repo: Path, stubs: Path
) -> None:
    """N10: only `--no-renames` in `tree_changes` lists the old `.py` of a staged `git mv`.

    Outside `backend/` (a `.md` there is code anyway) and staged with `git mv` (a plain `mv`
    shows a deletion and an untracked file). `diff.renames` is set, so the test does not
    depend on the machine's git config.
    """
    _git(gate_repo, "config", "diff.renames", "true")
    _commit(gate_repo, {"scripts/tool.py": "z = 1\n"})
    assert _gate(gate_repo, stubs)[0] == 0
    _git(gate_repo, "mv", "scripts/tool.py", "scripts/tool.md")
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


@needs_bash
@pytest.mark.parametrize("how", ["unstaged", "staged"])
def test_an_uncommitted_deletion_of_code_runs_the_full_gate(
    gate_repo: Path, stubs: Path, how: str
) -> None:
    """N11: a code file the head holds and the tree lacks; the commits since the marker are docs.

    `backend/b.py` goes and `backend/a.py` stays: the gate's backend steps `cd backend`.
    """
    green = _commit(gate_repo, {"backend/b.py": "y = 1\n"})
    assert _gate(gate_repo, stubs)[0] == 0
    _commit(gate_repo, {"README.md": "# Readme\nMore.\n"})
    if how == "unstaged":
        (gate_repo / "backend" / "b.py").unlink()
    else:
        _git(gate_repo, "rm", "-q", "backend/b.py")
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls
    assert json.loads(_green(stubs).read_text(encoding="utf-8"))["head"] == green


@needs_bash
def test_a_committed_deletion_of_code_runs_the_full_gate(gate_repo: Path, stubs: Path) -> None:
    """N11: the change list since the marker lists a deleted file (the tree is clean)."""
    _commit(gate_repo, {"backend/b.py": "y = 1\n"})
    assert _gate(gate_repo, stubs)[0] == 0
    _git(gate_repo, "rm", "-q", "backend/b.py")
    _commit(gate_repo, {"README.md": "# Readme\nMore.\n"})
    code, out, calls = _gate(gate_repo, stubs)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls


# POSIX sh: a call that matches GIT_FAIL fails with no output; every other call is real git.
GIT_STUB = """#!/bin/sh
if [ -n "${GIT_FAIL:-}" ]; then
  case "$*" in *"$GIT_FAIL"*) exit 1 ;; esac
fi
g="$REAL_GIT"
case "$g" in [A-Za-z]:*) g="$(cygpath -u "$g")" ;; esac
exec "$g" "$@"
"""


def _git_stub(stubs: Path) -> str:
    real = shutil.which("git")
    if real is None:
        pytest.skip("git not on the PATH")
    path = stubs / "git"
    path.write_text(GIT_STUB, encoding="utf-8", newline="\n")
    path.chmod(0o755)
    return real


@needs_bash
@pytest.mark.parametrize("failing", ["change list", "tree diff", "untracked list"])
def test_a_failing_git_call_never_reads_as_docs_only(
    gate_repo: Path, stubs: Path, failing: str
) -> None:
    """N12: when a git call of the change list fails, the gate runs in full (round 2 N9)."""
    real = _git_stub(stubs)
    green = _git(gate_repo, "rev-parse", "HEAD")
    assert _gate(gate_repo, stubs, REAL_GIT=real)[0] == 0
    _commit(gate_repo, {"README.md": "# Readme\nMore.\n"})
    fail = {
        "change list": f"--no-renames {green} HEAD",
        "tree diff": "diff --name-only --no-renames HEAD",
        "untracked list": "ls-files --others",
    }[failing]
    code, out, calls = _gate(gate_repo, stubs, REAL_GIT=real, GIT_FAIL=fail)
    assert code == 0, out
    assert "uv run pytest -v" in calls, (failing, calls)


@needs_bash
@pytest.mark.parametrize("failing", ["diff --name-only --no-renames HEAD", "ls-files --others"])
def test_a_failing_git_call_keeps_no_marker(gate_repo: Path, stubs: Path, failing: str) -> None:
    """N12: a full gate whose tree check fails counts the tree as dirty and writes no marker."""
    real = _git_stub(stubs)
    code, out, calls = _gate(gate_repo, stubs, REAL_GIT=real, GIT_FAIL=failing)
    assert code == 0, out
    assert "uv run pytest -v" in calls, calls
    assert not _green(stubs).exists()
