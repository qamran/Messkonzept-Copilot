"""MKC-570 review round 1 (PR #582 comment 7482511750, F5), red tests: ruling G-570-14.

The merge head G-570-4 accepts must be the coordinator's merge of `main`: exactly two
parents, the first the branch's last non-merge commit, the second an ancestor of BASE. The
reviewer's cases: a lane branch that merges a side branch (cut from the base, one code
commit the body lists) and an octopus merge of `main` and that side branch both passed with
the gate summary of the lane's last commit.
"""

from pathlib import Path

import pytest

from tests.test_pr_docs_report import (
    BACKLOG,
    COUNTS,
    LANE,
    STATUS,
    _body,
    _commit,
    _git,
    _good_branch,
    _report,
    _summary,
)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """The throwaway repository of `tests/test_pr_docs_report_570.py`, with a `base` tag."""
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


def _side(repo: Path) -> str:
    """A side branch cut from the base with one code commit; back on the lane branch."""
    _git(repo, "checkout", "-q", "-b", "side", "base")
    sha = _commit(repo, "MKC-42: side code", {"backend/side.py": "s = 1\n"})
    _git(repo, "checkout", "-q", "mkc-42-thing")
    return sha


def _main_moves(repo: Path) -> None:
    _git(repo, "checkout", "-q", "main")
    _commit(repo, "on main", {"other.txt": "o\n"})
    _git(repo, "checkout", "-q", "mkc-42-thing")


def _check(tmp_path: Path, repo: Path, shas: list[str], lane_head: str) -> tuple[int, str]:
    summary = _summary(tmp_path, repo, COUNTS, head=lane_head)
    return _report(
        repo, "--base", "main", "--body", str(_body(tmp_path, shas)), "--summary", str(summary)
    )


def test_a_merge_of_a_side_branch_is_not_the_coordinators_merge(tmp_path: Path, repo: Path) -> None:
    side = _side(repo)
    shas = _good_branch(repo)
    lane_head = _git(repo, "rev-parse", "HEAD")
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", "side")
    code, out = _check(tmp_path, repo, [side, *shas], lane_head)
    assert code == 1, out


def test_an_octopus_merge_is_not_the_coordinators_merge(tmp_path: Path, repo: Path) -> None:
    side = _side(repo)
    shas = _good_branch(repo)
    lane_head = _git(repo, "rev-parse", "HEAD")
    _main_moves(repo)
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", "main", "side")
    code, out = _check(tmp_path, repo, [side, *shas], lane_head)
    assert code == 1, out


def test_the_coordinators_merge_of_main_still_passes(tmp_path: Path, repo: Path) -> None:
    shas = _good_branch(repo)
    lane_head = _git(repo, "rev-parse", "HEAD")
    _main_moves(repo)
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", "main")
    code, out = _check(tmp_path, repo, shas, lane_head)
    assert code == 0, out
