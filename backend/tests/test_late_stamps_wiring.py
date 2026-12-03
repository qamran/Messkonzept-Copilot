"""MKC-305: the late-stamp check runs in the gate and in CI's `docs` job, AGENTS.md
"Restart files" names it, and `handoff/TEMPLATE.md` can be edited with a bumped stamp.

The check itself lives in `scripts/pr_docs_report.py` (MKC-334's stamp code, one place for
both sides of a stamp); its behaviour is tested in `test_pr_docs_report.py`.
"""

import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "scripts" / "pr_docs_report.py"
CI = ROOT / ".github" / "workflows" / "ci.yml"
GATE = ROOT / "scripts" / "pre_pr.sh"
sys.path.insert(0, str(ROOT / "scripts"))
import check_agents  # noqa: E402
import check_pre_pr  # noqa: E402

STAMP = re.compile(r"\*\*Last updated:\*\* \d{2}\.\d{2}\.\d{4}, \d{2}:\d{2}")


def _docs_job() -> str:
    return check_pre_pr.job_block(CI.read_text(encoding="utf-8"), "docs")


def _report_commands() -> list[str]:
    return [c for c in check_pre_pr.run_commands(_docs_job()) if "pr_docs_report.py" in c]


# ---- criterion 1: the gate and CI, kept in step by check_pre_pr.py ----


def test_ci_docs_job_runs_the_report() -> None:
    assert _report_commands(), check_pre_pr.run_commands(_docs_job())


def test_ci_docs_job_has_the_branch_history() -> None:
    """The check reads the branch's commits: a depth-1 checkout has none and no base."""
    commands = check_pre_pr.run_commands(_docs_job())
    assert "fetch-depth: 0" in _docs_job() or any("git fetch" in c for c in commands)


def test_the_gate_runs_the_ci_report_command() -> None:
    commands = _report_commands()
    gate = {line.strip() for line in GATE.read_text(encoding="utf-8").splitlines()}
    assert commands, "no report command in CI's docs job"
    assert [c for c in commands if c not in gate] == []


def test_check_pre_pr_catches_the_report_command_missing_from_the_gate(tmp_path: Path) -> None:
    commands = _report_commands()
    assert commands, "no report command in CI's docs job"
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    shutil.copy(CI, tmp_path / ".github" / "workflows" / "ci.yml")
    (tmp_path / "scripts").mkdir()
    kept = [
        line
        for line in GATE.read_text(encoding="utf-8").splitlines()
        if line.strip() not in commands
    ]
    (tmp_path / "scripts" / "pre_pr.sh").write_text("\n".join(kept) + "\n", encoding="utf-8")
    found = check_pre_pr.problems(tmp_path)
    assert any(commands[0] in p for p in found), found


# ---- CI's command, run as CI runs it: a merge ref on top of origin/main ----


def _git(repo: Path, *args: str, when: str | None = None) -> str:
    import os

    env = {**os.environ}
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    done = subprocess.run(
        ["git", *args], cwd=repo, env=env, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def _ci_checkout(tmp_path: Path, stamp: str) -> Path:
    """A branch commit at 11:00:30 writes a lane file stamped `stamp`; HEAD is detached on
    the merge of that branch into `main` (GitHub's refs/pull/N/merge); origin/main is set."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / "README.md").write_text("# Repo\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base", when="2026-12-03T09:00:30+01:00")
    _git(repo, "checkout", "-q", "-b", "mkc-42-thing")
    (repo / "handoff").mkdir()
    entry = f"- **{stamp.replace(',', '')}** MKC-42."
    lane = f"# Lane X\n\n**Last updated:** {stamp}\n\n## Recent log\n\n{entry}\n"
    (repo / "handoff" / "lane-x.md").write_text(lane, encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "MKC-42: log", when="2026-12-03T11:00:30+01:00")
    _git(repo, "update-ref", "refs/remotes/origin/main", "main")
    _git(repo, "checkout", "-q", "--detach", "main")
    _git(
        repo,
        "merge",
        "--no-ff",
        "-q",
        "-m",
        "Merge",
        "mkc-42-thing",
        when="2026-12-03T11:30:00+01:00",
    )
    return repo


def _run_ci_command(repo: Path) -> tuple[int, str]:
    command = _report_commands()[0]
    args = [sys.executable if a == "python3" else a for a in shlex.split(command)]
    args = [str(REPORT) if a.endswith("pr_docs_report.py") else a for a in args]
    done = subprocess.run(args, cwd=repo, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def test_ci_command_fails_a_late_stamp_on_the_merge_ref(tmp_path: Path) -> None:
    assert _report_commands(), "no report command in CI's docs job"
    code, out = _run_ci_command(_ci_checkout(tmp_path, "03.12.2026, 11:01"))
    assert code == 1, out
    assert "handoff/lane-x.md" in out, out


def test_ci_command_passes_a_current_stamp_on_the_merge_ref(tmp_path: Path) -> None:
    assert _report_commands(), "no report command in CI's docs job"
    code, out = _run_ci_command(_ci_checkout(tmp_path, "03.12.2026, 11:00"))
    assert code == 0, out


# ---- criterion 2: AGENTS.md "Restart files" names the check ----


def _restart_files(text: str) -> str:
    return next(line for line in text.splitlines() if line.startswith("**Restart files.**"))


def test_restart_files_names_the_late_stamp_check() -> None:
    paragraph = _restart_files((ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    assert "pr_docs_report.py" in paragraph, paragraph
    assert "later than" in paragraph, paragraph


def test_check_agents_catches_restart_files_without_the_check(tmp_path: Path) -> None:
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    paragraph = _restart_files(text)
    assert "pr_docs_report.py" in paragraph, paragraph
    without = paragraph.replace("pr_docs_report.py", "a script")
    (tmp_path / "AGENTS.md").write_text(text.replace(paragraph, without), encoding="utf-8")
    shutil.copy(ROOT / "CLAUDE.md", tmp_path / "CLAUDE.md")
    assert check_agents.problems(tmp_path) != []


# ---- criterion 3: a bumped template stamp passes test_check_handoff.py ----


def test_a_bumped_template_stamp_passes_the_handoff_tests(tmp_path: Path) -> None:
    """`test_check_handoff.py` reads the template's stamp from the file, so an edit of
    `handoff/TEMPLATE.md` that bumps its stamp (as MKC-334's check needs) still passes."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "check_handoff.py", tmp_path / "scripts" / "check_handoff.py")
    shutil.copy(ROOT / "HANDOFF.md", tmp_path / "HANDOFF.md")
    shutil.copytree(ROOT / "handoff", tmp_path / "handoff")
    status = "docs/241120261430-project-status.md"  # MKC-396: check_handoff.py reads it
    (tmp_path / "docs").mkdir()
    shutil.copy(ROOT / status, tmp_path / status)
    tests = tmp_path / "backend" / "tests"
    tests.mkdir(parents=True)
    shutil.copy(
        ROOT / "backend" / "tests" / "test_check_handoff.py", tests / "test_check_handoff.py"
    )
    template = tmp_path / "handoff" / "TEMPLATE.md"
    text = template.read_text(encoding="utf-8")
    old = STAMP.search(text)
    assert old, "handoff/TEMPLATE.md has no stamp"
    new = "**Last updated:** 03.12.2026, 09:15"
    if old.group(0) == new:
        new = "**Last updated:** 04.12.2026, 09:15"
    template.write_text(text.replace(old.group(0), new), encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tests)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_check_agents_catches_restart_files_without_later_than(tmp_path: Path) -> None:
    """Mutation pass: the paragraph without the rule ("later than") fails too, by name."""
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    paragraph = _restart_files(text)
    assert "later than" in paragraph, paragraph
    without = paragraph.replace("later than", "after")
    (tmp_path / "AGENTS.md").write_text(text.replace(paragraph, without), encoding="utf-8")
    shutil.copy(ROOT / "CLAUDE.md", tmp_path / "CLAUDE.md")
    found = check_agents.problems(tmp_path)
    assert any("later than" in p for p in found), found
