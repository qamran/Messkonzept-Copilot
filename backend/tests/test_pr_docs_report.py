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
    """Code, then the ticket's backlog entry and lane file: a lane branch that passes
    (MKC-396: a lane branch never touches the status doc)."""
    return [
        _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n"}),
        _commit(
            repo,
            "MKC-42: docs",
            {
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


def test_a_carried_pytest_line_is_marked_in_the_summary(tmp_path: Path, repo: Path) -> None:
    """MKC-396 (3): a docs-only gate carries the last green gate's pytest line forward."""
    shas = _good_branch(repo)
    green = _git(repo, "rev-parse", "HEAD~1")
    log = tmp_path / "gate.log"
    log.write_text(
        f"== backend: skipped, docs only since the green gate at {green[:7]}\n"
        f"pytest carried forward from the green gate at {green}\n{PYTEST_LINE}\n",
        encoding="utf-8",
    )
    summary = tmp_path / "out" / "summary.json"
    body = str(_body(tmp_path, shas))
    code, out = _report(repo, "--gate-log", str(log), "--summary", str(summary), "--body", body)
    assert code == 0, out
    data = json.loads(summary.read_text(encoding="utf-8"))
    head = _git(repo, "rev-parse", "HEAD")
    assert data == {"head": head, "pytest": COUNTS, "carried_from": green}
    assert f"carried from {green[:7]}" in out, out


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


def test_the_restart_file_need_not_name_the_open_pr(tmp_path: Path, repo: Path) -> None:
    """MKC-396 (5): no PR-naming commit; `--pr N` checks the body, not the restart file."""
    shas = _good_branch(repo)
    summary = _summary(tmp_path, repo)
    code, out = _report(
        repo, "--body", str(_body(tmp_path, shas)), "--summary", str(summary), "--pr", "8"
    )
    assert code == 0, out
    assert "PR #8" not in out, out


def test_the_restart_file_must_name_the_ticket(repo: Path) -> None:
    _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n"})
    _commit(repo, "MKC-42: lane", {LANE: "something else\n"})
    code, out = _report(repo)
    assert code == 1, out
    assert "MKC-42" in out


# ---- the ticket's docs ----


def test_a_lane_branch_without_a_status_doc_line_passes(repo: Path) -> None:
    """MKC-396 (2): the coordinator writes the status doc; a lane branch leaves it alone."""
    _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n", LANE: "MKC-42\n"})
    _commit(repo, "MKC-42: backlog", {BACKLOG: "### MKC-42\n"})
    code, out = _report(repo)
    assert code == 0, out
    assert STATUS not in out, out


def test_a_coordinator_branch_without_a_status_doc_line_only_warns(repo: Path) -> None:
    """MKC-396 (2): "the status doc names the ticket" is a warning, never a failure."""
    _commit(repo, "MKC-42: code", {"scripts/c.py": "z = 3\n"})
    _commit(repo, "MKC-42: log", {"HANDOFF.md": "MKC-42 log\n", BACKLOG: "### MKC-42\n"})
    code, out = _report(repo)
    assert code == 0, out
    assert "warning" in out.lower() and STATUS in out, out


@pytest.mark.parametrize(
    "files",
    [
        {"backend/a.py": "x = 1\n", LANE: "MKC-42\n", STATUS: "- MKC-42 line\n"},
        {LANE: "MKC-42 notes\n", STATUS: "- MKC-42 line\n"},
    ],
    ids=["code", "docs-only"],
)
def test_a_lane_branch_that_touches_the_status_doc_fails(repo: Path, files: dict[str, str]) -> None:
    """MKC-396 (2): one writer per shared doc; a lane PR touches no status-doc line."""
    _commit(repo, "MKC-42: work", files)
    code, out = _report(repo)
    assert code == 1, out
    assert STATUS in out and "lane" in out, out


def test_a_lane_branch_with_the_status_doc_in_a_later_commit_fails(repo: Path) -> None:
    _good_branch(repo)
    _commit(repo, "MKC-42: status", {STATUS: "- MKC-42 line\n"})
    code, out = _report(repo)
    assert code == 1, out
    assert STATUS in out, out


def test_a_status_doc_change_from_a_merge_of_main_passes(repo: Path) -> None:
    """The coordinator's status doc lines reach a lane branch through a merge of `main`."""
    _good_branch(repo)
    _git(repo, "checkout", "-q", "main")
    _commit(repo, "MKC-41: coordinator", {STATUS: "- MKC-41 line\n"})
    _git(repo, "checkout", "-q", "mkc-42-thing")
    _git(repo, "merge", "-q", "--no-edit", "main")
    _git(repo, "tag", "-f", "base", "main")  # the base is origin/main, which holds it
    code, out = _report(repo)
    assert code == 0, out


def test_a_coordinator_branch_may_touch_the_status_doc(repo: Path) -> None:
    _commit(repo, "MKC-42: code", {"scripts/c.py": "z = 3\n"})
    _commit(repo, "MKC-42: log", {"HANDOFF.md": "MKC-42 log\n", STATUS: "- MKC-42 line\n"})
    code, out = _report(repo)
    assert code == 0, out


def test_an_untouched_backlog_is_only_a_warning(repo: Path) -> None:
    _commit(
        repo,
        "MKC-42: code",
        {"backend/a.py": "x = 1\n", LANE: "MKC-42\n"},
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


# ---- MKC-334: never pass a check that could not run ----


def _gh_env(tmp_path: Path, script_body: str) -> dict[str, str]:
    """A `gh` on the PATH that runs `script_body` (Python) for any call."""
    import os

    bin_dir = tmp_path / "bin_gh"
    bin_dir.mkdir()
    script = bin_dir / "gh_script.py"
    script.write_text(script_body, encoding="utf-8")
    if sys.platform == "win32":
        (bin_dir / "gh.cmd").write_text(f'@"{sys.executable}" "{script}"\n', encoding="utf-8")
    else:
        gh = bin_dir / "gh"
        gh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}"\n', encoding="utf-8")
        gh.chmod(0o755)
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}


def _no_gh_env(tmp_path: Path) -> dict[str, str]:
    """The PATH without any directory that holds a `gh`, with `git` kept.

    Where `gh` and `git` share a directory (`/usr/bin` on CI's runner), `git` is put back
    through a link in a directory of its own.
    """
    import os
    import shutil

    git = shutil.which("git")
    assert git is not None
    keep = [
        p for p in os.environ["PATH"].split(os.pathsep) if p and shutil.which("gh", path=p) is None
    ]
    if shutil.which("git", path=os.pathsep.join(keep)) is None:
        if sys.platform == "win32":
            pytest.skip("git and gh share a PATH directory")
        git_dir = tmp_path / "bin_git"
        git_dir.mkdir()
        (git_dir / "git").symlink_to(git)
        keep.insert(0, str(git_dir))
    return {**os.environ, "PATH": os.pathsep.join(keep)}


@pytest.mark.parametrize(
    "gh_script",
    [
        "import sys\nprint('GraphQL: no such PR', file=sys.stderr)\nsys.exit(1)\n",
        "print('this is not json')\n",
    ],
    ids=["gh-exits-1", "gh-prints-no-json"],
)
def test_pr_fails_when_gh_cannot_read_the_body(tmp_path: Path, repo: Path, gh_script: str) -> None:
    """MKC-334 (1): with `--pr N` given, a body that can't be read is a failure, not a skip."""
    _good_branch(repo)
    env = _gh_env(tmp_path, gh_script)
    code, out = _report_env(repo, env, "--pr", "7", "--summary", str(_summary(tmp_path, repo)))
    assert code == 1, out
    assert "no --pr" not in out, out
    assert "Traceback" not in out, out
    assert "7" in out, out


def test_pr_fails_when_gh_is_not_installed(tmp_path: Path, repo: Path) -> None:
    _good_branch(repo)
    code, out = _report_env(
        repo, _no_gh_env(tmp_path), "--pr", "7", "--summary", str(_summary(tmp_path, repo))
    )
    assert code == 1, out
    assert "no --pr" not in out, out
    assert "Traceback" not in out, out
    assert "gh" in out, out


def _as_ticket_30(repo: Path) -> None:
    _git(repo, "branch", "-m", "mkc-30-thing")


def test_the_ticket_key_is_a_whole_word(repo: Path) -> None:
    """MKC-334 (3): `MKC-30` is not satisfied by `MKC-309`."""
    _as_ticket_30(repo)
    _commit(repo, "MKC-30: code", {"backend/a.py": "x = 1\n"})
    lane = "In progress: MKC-309 only.\n"
    _commit(repo, "MKC-30: docs", {LANE: lane, BACKLOG: "### MKC-30: thing\n"})
    code, out = _report(repo)
    assert code == 1, out
    assert LANE in out, out


@pytest.mark.parametrize(
    "lane", ["In progress: MKC-30: a thing.\n", "Ticket `MKC-30` (#30), then MKC-309.\n"]
)
def test_the_ticket_key_as_a_word_still_passes(repo: Path, lane: str) -> None:
    _as_ticket_30(repo)
    _commit(repo, "MKC-30: code", {"backend/a.py": "x = 1\n"})
    _commit(repo, "MKC-30: docs", {LANE: lane, BACKLOG: "### MKC-30: thing\n"})
    code, out = _report(repo)
    assert code == 0, out


# ---- MKC-334 (5): a "Last updated" line older than its file's last change ----


def _dated_commit(repo: Path, message: str, files: dict[str, str], when: str) -> None:
    """Write `files` in full and commit with author and committer date `when` (ISO, +0100)."""
    import os

    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(repo, "add", ".")
    env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    subprocess.run(
        ["git", "commit", "-q", "-m", message], cwd=repo, env=env, check=True, capture_output=True
    )


def _doc(title: str, stamp: str, body: str) -> str:
    return f"# {title}\n\n**Last updated:** {stamp}\n\n{body}"


FIRST = "2026-12-02T10:00:30+01:00"
SECOND = "2026-12-03T11:00:30+01:00"


def _dated_branch(repo: Path, restart: str, stale: str | None, second_stamp: str) -> None:
    """Code and docs on 02.12. 10:00; a second code and docs commit on 03.12. 11:00 that
    updates every "Last updated" line to `second_stamp`, except in `stale`."""

    def status(text: str) -> dict[str, str]:
        return {STATUS: text} if restart == "HANDOFF.md" else {}

    _dated_commit(
        repo,
        "MKC-42: code and docs",
        {
            "backend/a.py": "x = 1\n",
            restart: _doc("Restart", "02.12.2026, 10:00", "MKC-42 in progress, PR #7.\n"),
            BACKLOG: "# Backlog\n### MKC-42: thing\n",
            # MKC-396 (2): only the coordinator's branch (HANDOFF.md) writes the status doc
            **status(_doc("Status", "02.12.2026, 10:00", "- **MKC-42:** a thing.\n")),
        },
        FIRST,
    )

    def stamp(path: str) -> str:
        return "02.12.2026, 10:00" if path == stale else second_stamp

    _dated_commit(
        repo,
        "MKC-42: fix and docs",
        {
            "backend/a.py": "x = 2\n",
            restart: _doc("Restart", stamp(restart), "MKC-42 in progress, PR #7.\nFixed.\n"),
            **status(_doc("Status", stamp(STATUS), "- **MKC-42:** a thing.\n- MKC-42 fixed.\n")),
        },
        SECOND,
    )


@pytest.mark.parametrize(
    ("restart", "stale"),
    [(LANE, LANE), ("HANDOFF.md", "HANDOFF.md"), ("HANDOFF.md", STATUS)],
    ids=["lane-file", "handoff", "status-doc-coordinator"],
)
def test_a_stale_last_updated_line_fails(repo: Path, restart: str, stale: str) -> None:
    """MKC-334 (5): the file changed on 03.12. 11:00, its line still says 02.12. 10:00."""
    _dated_branch(repo, restart, stale, "03.12.2026, 11:00")
    code, out = _report(repo)
    assert code == 1, out
    assert stale in out, out
    assert "Last updated" in out, out


@pytest.mark.parametrize("second_stamp", ["03.12.2026, 11:00", "03.12.2026, 10:59"])
@pytest.mark.parametrize("restart", [LANE, "HANDOFF.md"])
def test_a_current_last_updated_line_passes(repo: Path, restart: str, second_stamp: str) -> None:
    """The time is taken with `date` just before the commit: the same minute, or one before."""
    _dated_branch(repo, restart, None, second_stamp)
    code, out = _report(repo)
    assert code == 0, out


# ---- MKC-334.2: the coordinator's rulings 2 and 5 (whole words) ----


def test_a_sub_issue_key_names_the_ticket(repo: Path) -> None:
    """Ruling 2: `MKC-30.1` (a sub-issue key) counts as naming `MKC-30`."""
    _as_ticket_30(repo)
    _commit(repo, "MKC-30.1: code", {"backend/a.py": "x = 1\n"})
    _commit(
        repo,
        "MKC-30.1: docs",
        {LANE: "In progress: MKC-30.1.\n", BACKLOG: "MKC-30.1\n"},
    )
    code, out = _report(repo)
    assert code == 0, out


def test_no_pr_number_check_is_left(tmp_path: Path, repo: Path) -> None:
    """MKC-396 (5) replaces ruling 5: a restart file naming `PR #70` passes `--pr 7` too."""
    _commit(repo, "MKC-42: code", {"backend/a.py": "x = 1\n"})
    _commit(repo, "MKC-42: docs", {BACKLOG: "MKC-42\n", LANE: "MKC-42, PR #70 open.\n"})
    shas = [_git(repo, "rev-parse", "--short=7", r) for r in ("HEAD~1", "HEAD")]
    summary = _summary(tmp_path, repo)
    code, out = _report(
        repo, "--body", str(_body(tmp_path, shas)), "--summary", str(summary), "--pr", "7"
    )
    assert code == 0, out


# ---- MKC-334.3: the coordinator's ruling 1 (docs-only branches too) ----


def test_a_stale_last_updated_line_fails_on_a_docs_only_branch(repo: Path) -> None:
    """Ruling 1: the PR #332 case was a coordinator branch that changed only Markdown."""
    _dated_commit(
        repo,
        "MKC-42: log",
        {"HANDOFF.md": _doc("Handoff", "02.12.2026, 10:00", "MKC-42.\n")},
        FIRST,
    )
    _dated_commit(
        repo,
        "MKC-42: log again",
        {"HANDOFF.md": _doc("Handoff", "02.12.2026, 10:00", "MKC-42.\nMore.\n")},
        SECOND,
    )
    code, out = _report(repo)
    assert code == 1, out
    assert "HANDOFF.md" in out, out
    assert "Last updated" in out, out


# ---- MKC-334 mutation pass (test agent): gaps the first tests left open ----


@pytest.mark.parametrize(
    "reply",
    ['{"number": 7}', '{"number": 7, "body": null}', "[]"],
    ids=["no-body-key", "null-body", "a-list"],
)
def test_pr_fails_when_gh_gives_json_without_a_body(tmp_path: Path, repo: Path, reply: str) -> None:
    """Scope 1: JSON that holds no body string is a failure, not a traceback."""
    _good_branch(repo)
    env = _gh_env(tmp_path, f"print({reply!r})\n")
    code, out = _report_env(repo, env, "--pr", "7", "--summary", str(_summary(tmp_path, repo)))
    assert code == 1, out
    assert "Traceback" not in out, out
    assert "PR #7" in out, out


def test_body_wins_over_pr(tmp_path: Path, repo: Path) -> None:
    """With `--body` and `--pr` both given, the file is checked and `gh` is not needed."""
    shas = _good_branch(repo)
    env = _gh_env(tmp_path, "import sys\nsys.exit(1)\n")
    code, out = _report_env(
        repo,
        env,
        "--body",
        str(_body(tmp_path, shas)),
        "--pr",
        "7",
        "--summary",
        str(_summary(tmp_path, repo)),
    )
    assert code == 0, out


def test_the_backlog_warning_needs_the_key_as_a_word(repo: Path) -> None:
    """The backlog check uses the same whole-word match: `MKC-309` still warns for `MKC-30`."""
    _as_ticket_30(repo)
    _commit(repo, "MKC-30: code", {"backend/a.py": "x = 1\n"})
    _commit(
        repo,
        "MKC-30: docs",
        {LANE: "In progress: MKC-30.\n", BACKLOG: "### MKC-309\n"},
    )
    code, out = _report(repo)
    assert code == 0, out
    assert "warning" in out.lower(), out
    assert BACKLOG in out, out


EDGE = "2026-12-03T11:00:00+01:00"


@pytest.mark.parametrize(
    ("stamp", "expected"), [("03.12.2026, 10:49", 1), ("03.12.2026, 10:50", 0)]
)
def test_the_stamp_tolerance_is_ten_minutes_of_wall_clock_time(
    repo: Path, stamp: str, expected: int
) -> None:
    """The commit is at 11:00:00 local time (+01:00): 10:50 is the oldest stamp that passes."""
    _dated_commit(repo, "MKC-42: log", {"HANDOFF.md": _doc("Handoff", stamp, "MKC-42.\n")}, EDGE)
    code, out = _report(repo)
    assert code == expected, out


def test_a_deleted_markdown_file_is_not_read(repo: Path) -> None:
    """A branch that deletes a stamped Markdown file passes the stamp check."""
    _dated_commit(
        repo, "MKC-42: notes", {"docs/notes.md": _doc("Notes", "02.12.2026, 10:00", "x\n")}, FIRST
    )
    (repo / "docs" / "notes.md").unlink()
    _dated_commit(repo, "MKC-42: drop the notes", {}, SECOND)
    code, out = _report(repo)
    assert code == 0, out
    assert "Traceback" not in out, out


# ---- MKC-305: a written time later than the commit that wrote it ----
#
# Docs-only branches, so the restart and status checks can't cause an exit 1. Every
# "Last updated" line also stays within MKC-334's 10 minutes, so only the late side fails.

LATE_COMMIT = "2026-12-03T11:00:30+01:00"
LATE_PATHS = [LANE, "HANDOFF.md", STATUS]


def _logged(title: str, stamp: str, entries: list[str]) -> str:
    """The stamp on line 3; the log entries from line 9 on."""
    head = [f"# {title}", "", f"**Last updated:** {stamp}", "", "## Recent log", "", "Text.", ""]
    return "\n".join([*head, *entries]) + "\n"


def _commit_dates(
    repo: Path, message: str, files: dict[str, str], author: str, committer: str
) -> None:
    import os

    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    _git(repo, "add", ".")
    env = {**os.environ, "GIT_AUTHOR_DATE": author, "GIT_COMMITTER_DATE": committer}
    subprocess.run(
        ["git", "commit", "-q", "-m", message], cwd=repo, env=env, check=True, capture_output=True
    )


@pytest.mark.parametrize("path", LATE_PATHS)
def test_a_last_updated_line_later_than_its_commit_fails(repo: Path, path: str) -> None:
    """MKC-305: the commit is at 11:00:30, its "Last updated" line says 11:01."""
    text = _logged("Doc", "03.12.2026, 11:01", ["- **03.12.2026 10:58** MKC-42 started."])
    _dated_commit(repo, "MKC-42: log", {path: text}, LATE_COMMIT)
    code, out = _report(repo)
    assert code == 1, out
    assert f"{path}:3" in out, out  # the file and the line
    assert "03.12.2026, 11:01" in out, out  # the written time
    assert "11:00" in out, out  # the commit time


@pytest.mark.parametrize("path", LATE_PATHS)
def test_a_log_entry_later_than_its_commit_fails(repo: Path, path: str) -> None:
    """MKC-305: a new `- **dd.MM.yyyy HH:MM**` entry one minute after its commit."""
    text = _logged("Doc", "03.12.2026, 11:00", ["- **03.12.2026 11:01** MKC-42 started."])
    _dated_commit(repo, "MKC-42: log", {path: text}, LATE_COMMIT)
    code, out = _report(repo)
    assert code == 1, out
    assert f"{path}:9" in out, out
    assert "03.12.2026 11:01" in out, out
    assert "11:00" in out, out


def test_the_commit_that_wrote_the_line_counts_not_the_last_one(repo: Path) -> None:
    """MKC-305: commit 1 (11:00:30) adds an 11:01 entry; commit 2 (12:00:30) adds a valid
    entry and stamp but leaves the late one. The late entry is measured against commit 1."""
    late = "- **03.12.2026 11:01** MKC-42 started."
    _dated_commit(
        repo, "MKC-42: log", {LANE: _logged("Lane", "03.12.2026, 11:00", [late])}, LATE_COMMIT
    )
    second = _logged("Lane", "03.12.2026, 12:00", ["- **03.12.2026 12:00** MKC-42 more.", late])
    _dated_commit(repo, "MKC-42: log again", {LANE: second}, "2026-12-03T12:00:30+01:00")
    code, out = _report(repo)
    assert code == 1, out
    assert LANE in out, out
    assert "03.12.2026 11:01" in out, out
    assert "11:00" in out, out


def test_the_committer_time_counts_not_the_author_time(repo: Path) -> None:
    """MKC-305: authored 11:05, committed 11:00:30; a stamp of 11:03 is late."""
    text = _logged("Lane", "03.12.2026, 11:03", ["- **03.12.2026 10:58** MKC-42 started."])
    _commit_dates(repo, "MKC-42: log", {LANE: text}, "2026-12-03T11:05:00+01:00", LATE_COMMIT)
    code, out = _report(repo)
    assert code == 1, out
    assert "03.12.2026, 11:03" in out, out


def test_a_stamp_on_the_next_day_is_late(repo: Path) -> None:
    """MKC-305: committed 03.12. 23:59:30, stamped 04.12. 00:00."""
    text = _logged("Lane", "04.12.2026, 00:00", ["- **03.12.2026 23:58** MKC-42 started."])
    _dated_commit(repo, "MKC-42: log", {LANE: text}, "2026-12-03T23:59:30+01:00")
    code, out = _report(repo)
    assert code == 1, out
    assert "04.12.2026, 00:00" in out, out


# Controls (green on arrival): what the late check must let pass.


@pytest.mark.parametrize("written", ["11:00", "10:59"])
@pytest.mark.parametrize("path", LATE_PATHS)
def test_a_time_in_or_before_the_commit_minute_passes(repo: Path, path: str, written: str) -> None:
    """Minute precision: committed 11:00:59; 11:00 (the same minute) and 10:59 pass."""
    text = _logged("Doc", f"03.12.2026, {written}", [f"- **03.12.2026 {written}** MKC-42 started."])
    _dated_commit(repo, "MKC-42: log", {path: text}, "2026-12-03T11:00:59+01:00")
    code, out = _report(repo)
    assert code == 0, out


def test_an_entry_the_branch_did_not_add_is_not_checked(repo: Path) -> None:
    """`main` already holds an 11:05 entry; the branch adds an 11:02 entry at 11:02:30."""
    old = "- **03.12.2026 11:05** On main already."
    _git(repo, "checkout", "-q", "main")
    _dated_commit(
        repo,
        "MKC-41: log",
        {"HANDOFF.md": _logged("Handoff", "03.12.2026, 11:05", [old])},
        LATE_COMMIT,
    )
    _git(repo, "tag", "-f", "base")
    _git(repo, "checkout", "-q", "-B", "mkc-42-thing", "main")
    new = _logged("Handoff", "03.12.2026, 11:02", ["- **03.12.2026 11:02** MKC-42 started.", old])
    _dated_commit(repo, "MKC-42: log", {"HANDOFF.md": new}, "2026-12-03T11:02:30+01:00")
    code, out = _report(repo)
    assert code == 0, out


def test_a_merge_of_main_is_ignored(repo: Path) -> None:
    """`main` gains a late line (11:05 at 11:00:30); the branch merges it at 11:02:00. The
    merge brings the line in, but no branch commit wrote it."""
    import os

    _dated_commit(
        repo,
        "MKC-42: log",
        {LANE: _logged("Lane", "03.12.2026, 10:00", ["- **03.12.2026 10:00** MKC-42 started."])},
        "2026-12-03T10:00:30+01:00",
    )
    _git(repo, "checkout", "-q", "main")
    late = _logged("Handoff", "03.12.2026, 11:05", ["- **03.12.2026 11:05** Late on main."])
    _dated_commit(repo, "MKC-41: log", {"HANDOFF.md": late}, LATE_COMMIT)
    _git(repo, "checkout", "-q", "mkc-42-thing")
    when = "2026-12-03T11:02:00+01:00"
    env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    subprocess.run(
        ["git", "merge", "--no-ff", "--no-edit", "-q", "main"],
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
    )
    code, out = _report(repo, "--base", "main")
    assert code == 0, out


def test_editing_the_template_with_a_bumped_stamp_passes(repo: Path) -> None:
    """MKC-305 criterion 3: `handoff/TEMPLATE.md` edited, its stamp set to the commit minute."""
    template = "handoff/TEMPLATE.md"
    _dated_commit(
        repo,
        "MKC-42: template",
        {template: _doc("Lane X", "27.11.2026, 19:20", "x\n")},
        "2026-11-27T19:20:30+01:00",
    )
    _git(repo, "tag", "-f", "base")
    _dated_commit(
        repo,
        "MKC-42: template",
        {template: _doc("Lane X", "03.12.2026, 11:00", "y\n")},
        LATE_COMMIT,
    )
    code, out = _report(repo)
    assert code == 0, out


def test_a_late_line_corrected_by_a_later_commit_passes(repo: Path) -> None:
    """MKC-305, coordinator ruling 1: each line is checked as it stands at the head, against
    the commit that last wrote it. Commit 1 (11:00:30) writes an 11:01 stamp and entry;
    commit 2 (11:05:30) corrects both to 11:00, so the branch passes without a rewrite."""
    late = _logged("Lane", "03.12.2026, 11:01", ["- **03.12.2026 11:01** MKC-42 started."])
    _dated_commit(repo, "MKC-42: log", {LANE: late}, LATE_COMMIT)
    code, out = _report(repo)
    assert code == 1, out
    fixed = _logged("Lane", "03.12.2026, 11:00", ["- **03.12.2026 11:00** MKC-42 started."])
    _dated_commit(repo, "MKC-42: fix the times", {LANE: fixed}, "2026-12-03T11:05:30+01:00")
    code, out = _report(repo)
    assert code == 0, out


# Mutation pass (test agent): gap tests for the late check.


@pytest.mark.parametrize("path", ["handoff/TEMPLATE.md", "docs/notes.md"])
def test_a_late_stamp_outside_the_logged_files_is_not_checked(repo: Path, path: str) -> None:
    """MKC-305 ruling 3 and the scope: only `HANDOFF.md`, `handoff/lane-*.md` and the status
    doc. An 11:01 stamp and entry at 11:00:30 in the template or another doc pass."""
    text = _logged("Doc", "03.12.2026, 11:01", ["- **03.12.2026 11:01** MKC-42 started."])
    _dated_commit(repo, "MKC-42: notes", {path: text}, LATE_COMMIT)
    code, out = _report(repo)
    assert code == 0, out


def test_the_message_names_the_line_at_the_head(repo: Path) -> None:
    """Commit 1 writes a late entry on line 9; commit 2 adds an entry above it, so at the
    head the late entry is on line 10, and the message names line 10."""
    late = "- **03.12.2026 11:01** MKC-42 started."
    _dated_commit(
        repo, "MKC-42: log", {LANE: _logged("Lane", "03.12.2026, 11:00", [late])}, LATE_COMMIT
    )
    second = _logged("Lane", "03.12.2026, 12:00", ["- **03.12.2026 12:00** MKC-42 more.", late])
    _dated_commit(repo, "MKC-42: log again", {LANE: second}, "2026-12-03T12:00:30+01:00")
    code, out = _report(repo)
    assert code == 1, out
    assert f"{LANE}:10 says 03.12.2026 11:01" in out, out


@pytest.mark.parametrize(
    ("written", "expected"), [("10:00", 0), ("10:01", 1)], ids=["same-minute", "late"]
)
def test_the_commit_offset_counts_not_the_machine_zone(
    repo: Path, written: str, expected: int
) -> None:
    """A commit at 10:00:30+00:00 (CET 11:00:30): its own offset counts, so 10:00 passes
    and 10:01 fails on any machine (a conversion to local time passes 10:01 in CET)."""
    text = _logged("Lane", f"03.12.2026, {written}", [f"- **03.12.2026 {written}** MKC-42."])
    _dated_commit(repo, "MKC-42: log", {LANE: text}, "2026-12-03T10:00:30+00:00")
    code, out = _report(repo)
    assert code == expected, out


def test_a_line_a_merge_commit_wrote_is_not_checked(repo: Path) -> None:
    """Ruling 1: only lines whose commit is a non-merge commit of base..HEAD. A merge of
    `main` (11:02:00) that adds an 11:05 entry while merging is not checked."""
    import os

    lane = _logged("Lane", "03.12.2026, 10:00", ["- **03.12.2026 10:00** MKC-42 started."])
    _dated_commit(repo, "MKC-42: log", {LANE: lane}, "2026-12-03T10:00:30+01:00")
    _git(repo, "checkout", "-q", "main")
    _dated_commit(repo, "MKC-41: readme", {"README.md": "# Repo\n"}, LATE_COMMIT)
    _git(repo, "checkout", "-q", "mkc-42-thing")
    when = "2026-12-03T11:02:00+01:00"
    env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    subprocess.run(
        ["git", "merge", "--no-ff", "--no-commit", "-q", "main"],
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
    )
    merged = lane + "- **03.12.2026 11:05** Written in the merge.\n"
    (repo / LANE).write_text(merged, encoding="utf-8")
    _git(repo, "add", LANE)
    subprocess.run(
        ["git", "commit", "-q", "--no-edit"], cwd=repo, env=env, check=True, capture_output=True
    )
    code, out = _report(repo)
    assert code == 0, out


def test_a_deleted_lane_file_is_not_blamed(repo: Path) -> None:
    """A branch that writes a lane file and then deletes it passes: no blame of a file that
    is gone at the head."""
    lane = _logged("Lane", "03.12.2026, 11:00", ["- **03.12.2026 11:00** MKC-42 started."])
    _dated_commit(repo, "MKC-42: log", {LANE: lane}, LATE_COMMIT)
    (repo / LANE).unlink()
    _dated_commit(repo, "MKC-42: drop the lane file", {}, "2026-12-03T11:05:30+01:00")
    code, out = _report(repo)
    assert code == 0, out
    assert "Traceback" not in out, out
