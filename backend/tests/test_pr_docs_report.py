"""MKC-309.1: `scripts/pr_docs_report.py` catches a stale PR body and a stale restart file.

Runs against throwaway git repositories and PR bodies, never the project's history.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "scripts" / "pr_docs_report.py"
STATUS = "docs/241120261430-project-status.md"
BACKLOG = "docs/superpowers/plans/241120261500-ticket-backlog.md"
LANE = "handoff/lane-x.md"
COUNTS = "2 passed, 1 skipped, 3 warnings"
PYTEST_LINE = f"=== {COUNTS} in 12.34s (0:00:12) ==="


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "commit.gpgsign", "false")
    for rel, text in {STATUS: "# Status\n", BACKLOG: "# Backlog\n", LANE: "# Lane X\n"}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    (root / "HANDOFF.md").write_text("# HANDOFF\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "tag", "base")
    _git(root, "checkout", "-q", "-b", "mkc-42-thing")
    return root


def _commit(repo: Path, message: str, files: dict[str, str]) -> str:
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        path.write_text(old + text, encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "--short=7", "HEAD")


def _good_branch(repo: Path) -> list[str]:
    """Code, then the ticket's docs and lane file: a branch that passes."""
    return [
        _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n"}),
        _commit(
            repo,
            "MKC-42: docs",
            {
                STATUS: "- **MKC-42 done:** a thing.\n",
                BACKLOG: "### MKC-42: thing\n",
                LANE: "In progress: MKC-42, PR #7 open (Testing).\n",
            },
        ),
    ]


def _summary(tmp_path: Path, repo: Path, counts: str = COUNTS, head: str | None = None) -> Path:
    path = tmp_path / "summary.json"
    sha = head or _git(repo, "rev-parse", "HEAD")
    path.write_text(json.dumps({"head": sha, "pytest": counts}), encoding="utf-8")
    return path


def _body(tmp_path: Path, shas: list[str], line: str = PYTEST_LINE, head: bool = True) -> Path:
    path = tmp_path / "body.md"
    lines = ["Closes #42", ""]
    if head:
        lines.append(f"Head: `{shas[-1]}`")
    lines += [f"- `{s}` a commit" for s in shas]
    lines += ["", "```", line, "pre-PR gate: all steps passed", "```", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _report(repo: Path, *args: str) -> tuple[int, str]:
    done = subprocess.run(
        [sys.executable, str(REPORT), "--base", "base", *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    return done.returncode, done.stdout + done.stderr


# ---- the PR body ----


def test_a_current_body_passes(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    summary = _summary(tmp_path, repo)
    code, out = _report(
        repo, "--body", str(_body(tmp_path, shas)), "--summary", str(summary), "--pr", "7"
    )
    assert code == 0, out


def test_a_body_missing_a_branch_commit_fails(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    summary = _summary(tmp_path, repo)
    body = _body(tmp_path, shas[1:])
    code, out = _report(repo, "--body", str(body), "--summary", str(summary))
    assert code == 1, out
    assert shas[0] in out


def test_a_body_not_naming_the_head_fails(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    _commit(repo, "MKC-42: lane file again", {LANE: "more\n"})
    summary = _summary(tmp_path, repo)
    code, out = _report(repo, "--body", str(_body(tmp_path, shas)), "--summary", str(summary))
    assert code == 1, out
    assert "head" in out.lower()


def test_stale_test_counts_fail(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    summary = _summary(tmp_path, repo, counts="3 passed, 1 skipped, 3 warnings")
    code, out = _report(repo, "--body", str(_body(tmp_path, shas)), "--summary", str(summary))
    assert code == 1, out
    assert "3 passed" in out


def test_a_body_without_a_pytest_line_fails(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    summary = _summary(tmp_path, repo)
    body = _body(tmp_path, shas, line="all good")
    code, out = _report(repo, "--body", str(body), "--summary", str(summary))
    assert code == 1, out


def test_a_summary_of_another_head_fails(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    summary = _summary(tmp_path, repo, head=_git(repo, "rev-parse", "HEAD~1"))
    code, out = _report(repo, "--body", str(_body(tmp_path, shas)), "--summary", str(summary))
    assert code == 1, out
    assert "pre_pr.sh" in out


def test_no_body_skips_the_body_checks(tmp_path: Path, repo: Path) -> None:
    _good_branch(repo)
    code, out = _report(repo, "--summary", str(tmp_path / "missing.json"))
    assert code == 0, out
    assert "no PR body" in out


def test_merge_commits_need_not_be_listed(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    _git(repo, "checkout", "-q", "main")
    _commit(repo, "on main", {"other.txt": "o\n"})
    _git(repo, "checkout", "-q", "mkc-42-thing")
    _git(repo, "merge", "-q", "--no-edit", "main")
    head = _git(repo, "rev-parse", "--short=7", "HEAD")
    summary = _summary(tmp_path, repo)
    body = _body(tmp_path, [*shas, head])
    code, out = _report(repo, "--base", "main", "--body", str(body), "--summary", str(summary))
    assert code == 0, out


# ---- the gate log ----


def test_the_gate_log_becomes_the_summary(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    log = tmp_path / "gate.log"
    log.write_text(
        "== backend: pytest\n=== 9 failed in 1s ===\nnoise\n" + PYTEST_LINE + "\n-- ok\n",
        encoding="utf-8",
    )
    summary = tmp_path / "out" / "summary.json"
    code, out = _report(
        repo,
        "--gate-log",
        str(log),
        "--summary",
        str(summary),
        "--body",
        str(_body(tmp_path, shas)),
    )
    assert code == 0, out
    data = json.loads(summary.read_text(encoding="utf-8"))
    assert data == {"head": _git(repo, "rev-parse", "HEAD"), "pytest": COUNTS}


# ---- the restart file ----


def test_code_after_the_lane_file_fails(repo: Path) -> None:
    _good_branch(repo)
    _commit(repo, "MKC-42: late fix", {"frontend/b.ts": "let b = 2\n"})
    code, out = _report(repo)
    assert code == 1, out
    assert LANE in out


def test_code_and_lane_file_in_one_commit_pass(repo: Path) -> None:
    _good_branch(repo)
    _commit(repo, "MKC-42: fix", {"backend/a.py": "y = 2\n", LANE: "fixed\n"})
    code, out = _report(repo)
    assert code == 0, out


def test_a_code_branch_without_a_restart_file_fails(repo: Path) -> None:
    _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n", STATUS: "MKC-42 line\n"})
    code, out = _report(repo)
    assert code == 1, out
    assert "restart file" in out


def test_the_coordinator_restart_file_is_handoff(repo: Path) -> None:
    _commit(repo, "MKC-42: code", {"scripts/c.py": "z = 3\n"})
    _commit(repo, "MKC-42: log", {"HANDOFF.md": "MKC-42 log\n", STATUS: "MKC-42 line\n"})
    code, out = _report(repo)
    assert code == 0, out


def test_a_docs_only_branch_passes(repo: Path) -> None:
    _commit(repo, "MKC-42: notes", {"docs/notes.md": "notes\n"})
    code, out = _report(repo)
    assert code == 0, out


@pytest.mark.parametrize(
    "files",
    [{"backend/uv.lock": "lock\n"}, {"backend/migrations/versions/0021_x.py": "rev = 1\n"}],
)
def test_a_coordinator_lock_or_rechain_commit_is_exempt(repo: Path, files: dict[str, str]) -> None:
    _good_branch(repo)
    _commit(repo, "MKC-42: coordinator", files)
    code, out = _report(repo)
    assert code == 0, out


def test_the_restart_file_must_name_the_open_pr(repo: Path) -> None:
    _good_branch(repo)
    code, out = _report(repo, "--pr", "8")
    assert code == 1, out
    assert "PR #8" in out


def test_the_restart_file_must_name_the_ticket(repo: Path) -> None:
    _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n", STATUS: "MKC-42 line\n"})
    _commit(repo, "MKC-42: lane", {LANE: "something else\n"})
    code, out = _report(repo)
    assert code == 1, out
    assert "MKC-42" in out


# ---- the ticket's docs ----


def test_code_without_a_status_doc_line_fails(repo: Path) -> None:
    _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n", LANE: "MKC-42\n"})
    code, out = _report(repo)
    assert code == 1, out
    assert STATUS in out


def test_an_untouched_backlog_is_only_a_warning(repo: Path) -> None:
    _commit(
        repo,
        "MKC-42: code",
        {"backend/a.py": "x = 1\n", LANE: "MKC-42\n", STATUS: "MKC-42 line\n"},
    )
    code, out = _report(repo)
    assert code == 0, out
    assert "warning" in out.lower()
    assert BACKLOG in out


# ---- the open PR's body is read only with --pr (the gate never reads it) ----


def _fake_gh(tmp_path: Path) -> dict[str, str]:
    """A `gh` on the PATH that answers `pr view` with a stale body for PR #7."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    reply = json.dumps({"number": 7, "body": "Head: `0000000`, nothing else"})
    script = bin_dir / "gh_reply.py"
    script.write_text(f"print({reply!r})\n", encoding="utf-8")
    if sys.platform == "win32":
        (bin_dir / "gh.cmd").write_text(f'@"{sys.executable}" "{script}"\n', encoding="utf-8")
    else:
        gh = bin_dir / "gh"
        gh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}"\n', encoding="utf-8")
        gh.chmod(0o755)
    import os

    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}


def _report_env(repo: Path, env: dict[str, str], *args: str) -> tuple[int, str]:
    done = subprocess.run(
        [sys.executable, str(REPORT), "--base", "base", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env,
    )
    return done.returncode, done.stdout + done.stderr


def test_without_pr_the_open_pr_body_is_not_read(tmp_path: Path, repo: Path) -> None:
    """After a new commit the open PR's body is always stale until it is edited, so the
    gate (no --body, no --pr) must not fail on it; `--pr N` checks it afterwards."""
    _good_branch(repo)
    env = _fake_gh(tmp_path)
    code, out = _report_env(repo, env, "--summary", str(_summary(tmp_path, repo)))
    assert code == 0, out
    assert "no PR body" in out


def test_with_pr_the_open_pr_body_is_checked(tmp_path: Path, repo: Path) -> None:
    _good_branch(repo)
    env = _fake_gh(tmp_path)
    code, out = _report_env(repo, env, "--pr", "7", "--summary", str(_summary(tmp_path, repo)))
    assert code == 1, out
    assert "head commit" in out
