"""MKC-570 (lane G, rulings G-570-1 and G-570-4), red tests: `scripts/pr_docs_report.py`.

- A gate that ran the selected tests prints the selector's summary line
  (`select_tests: selected <n> test modules: <reason>`) into its log. The PR body carries
  that line as the gate printed it (the mark that its pytest line is a selected run); a body
  without it fails, naming `select_tests`. With 0 selected the gate has no pytest line, and a
  body with the mark and no pytest line passes. A full-suite gate needs no mark.
- G-570-4: when HEAD is a merge commit (the coordinator's merge of `main`) whose first
  parent is the branch's last non-merge commit, the body may name that commit as the head,
  and a gate summary of that commit counts. A summary of an older commit still fails.

Throwaway git repositories, with the helpers of `tests/test_pr_docs_report.py`.
"""

from pathlib import Path

import pytest

from tests.test_pr_docs_report import (
    BACKLOG,
    COUNTS,
    LANE,
    PYTEST_LINE,
    STATUS,
    _body,
    _commit,
    _git,
    _good_branch,
    _report,
    _summary,
)

MARK = "select_tests: selected 3 test modules: 1 changed mkc module"
NONE = "select_tests: selected 0 test modules: docs only"
FULL = "select_tests: full suite: backend/pyproject.toml changed"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """The same throwaway repository as `tests/test_pr_docs_report.py`'s fixture."""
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


def _log(tmp_path: Path, *lines: str) -> Path:
    log = tmp_path / "gate.log"
    log.write_text("== backend: pytest\n" + "\n".join(lines) + "\n-- ok\n", encoding="utf-8")
    return log


def _with(body: Path, *lines: str) -> Path:
    body.write_text(body.read_text(encoding="utf-8") + "\n".join(lines) + "\n", encoding="utf-8")
    return body


def _gate_report(tmp_path: Path, repo: Path, log: Path, body: Path) -> tuple[int, str]:
    summary = tmp_path / "out" / "summary.json"
    return _report(repo, "--gate-log", str(log), "--summary", str(summary), "--body", str(body))


# --- a selected run is marked ------------------------------------------------------------


def test_a_marked_selected_line_passes(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    body = _with(_body(tmp_path, shas), "```", MARK, "```")
    code, out = _gate_report(tmp_path, repo, _log(tmp_path, MARK, PYTEST_LINE), body)
    assert code == 0, out


def test_a_selected_line_without_the_mark_fails(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    code, out = _gate_report(
        tmp_path, repo, _log(tmp_path, MARK, PYTEST_LINE), _body(tmp_path, shas)
    )
    assert code == 1, out
    assert "select_tests" in out, out


def test_zero_selected_with_the_mark_and_no_pytest_line_passes(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    body = tmp_path / "body.md"
    lines = ["Closes #42", "", f"Head: `{shas[-1]}`", *[f"- `{s}` a commit" for s in shas]]
    body.write_text("\n".join([*lines, "", "```", NONE, "```", ""]), encoding="utf-8")
    code, out = _gate_report(tmp_path, repo, _log(tmp_path, NONE), body)
    assert code == 0, out


def test_zero_selected_without_the_mark_fails(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    body = tmp_path / "body.md"
    lines = ["Closes #42", "", f"Head: `{shas[-1]}`", *[f"- `{s}` a commit" for s in shas]]
    body.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, out = _gate_report(tmp_path, repo, _log(tmp_path, NONE), body)
    assert code == 1, out


def test_a_full_suite_line_needs_no_mark(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    code, out = _gate_report(
        tmp_path, repo, _log(tmp_path, FULL, PYTEST_LINE), _body(tmp_path, shas)
    )
    assert code == 0, out


# --- G-570-4: the coordinator's merge of main as the head --------------------------------


def _merge_main(repo: Path) -> None:
    _git(repo, "checkout", "-q", "main")
    _commit(repo, "on main", {"other.txt": "o\n"})
    _git(repo, "checkout", "-q", "mkc-42-thing")
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", "main")


def test_a_merge_head_may_be_named_by_the_last_lane_commit(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    lane_head = _git(repo, "rev-parse", "HEAD")
    _merge_main(repo)
    summary = _summary(tmp_path, repo, COUNTS, head=lane_head)
    code, out = _report(
        repo, "--base", "main", "--body", str(_body(tmp_path, shas)), "--summary", str(summary)
    )
    assert code == 0, out


def test_a_merge_head_with_an_older_summary_fails(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    first = _git(repo, "rev-parse", "HEAD~1")
    _merge_main(repo)
    summary = _summary(tmp_path, repo, COUNTS, head=first)
    code, out = _report(
        repo, "--base", "main", "--body", str(_body(tmp_path, shas)), "--summary", str(summary)
    )
    assert code == 1, out


def test_a_non_merge_head_must_still_be_named(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    _commit(repo, "MKC-42: more", {LANE: "More.\n"})
    summary = _summary(tmp_path, repo, COUNTS, head=_git(repo, "rev-parse", "HEAD~1"))
    code, out = _report(repo, "--body", str(_body(tmp_path, shas)), "--summary", str(summary))
    assert code == 1, out
