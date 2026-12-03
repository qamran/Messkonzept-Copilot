"""MKC-396: the faster merge loop's rules, in AGENTS.md and the status doc.

- (1) A PR is updated from `main` only when GitHub reports a conflict, or after another PR
  with a migration or a `uv.lock` change merged (branch protection `strict = false`).
- (2) One writer per shared doc: lanes never edit the status doc; the coordinator writes it.
- (4) The status doc's ticket sections carry no temporary state words; `check_handoff.py`
  fails on them (backticked identifiers such as `pending_approval` are not state).

`scripts/check_agents.py` and `scripts/check_handoff.py` (CI's `docs` job) hold both.
"""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
STATUS = "docs/241120261430-project-status.md"
sys.path.insert(0, str(ROOT / "scripts"))
import check_agents  # noqa: E402
import check_handoff  # noqa: E402


def _agents() -> str:
    return (ROOT / "AGENTS.md").read_text(encoding="utf-8")


def _bullet(text: str, start: str) -> str:
    return next((line for line in text.splitlines() if line.startswith(start)), "")


def _copy_agents(tmp_path: Path, text: str) -> Path:
    (tmp_path / "AGENTS.md").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "CLAUDE.md", tmp_path / "CLAUDE.md")
    return tmp_path


# ---- (1) the merge queue ----


def test_the_merge_queue_updates_a_pr_only_on_a_conflict() -> None:
    line = _bullet(_agents(), "- **Merge queue:**")
    assert "only when GitHub reports a conflict" in line, line
    assert "migration" in line and "uv.lock" in line, line


def test_the_deploy_gates_wait_for_mains_ci() -> None:
    """`main`'s own `ci` run is the safety net once branches need not be up to date."""
    line = _bullet(_agents(), "- **Coordinator")
    assert "`ci` run on `main`" in line, line


@pytest.mark.parametrize(
    ("bullet", "phrase"),
    [
        ("- **Merge queue:**", "only when GitHub reports a conflict"),
        ("- **Coordinator", "`ci` run on `main`"),
        ("  - Status doc", "coordinator only"),
    ],
)
def test_check_agents_catches_a_missing_merge_loop_rule(
    tmp_path: Path, bullet: str, phrase: str
) -> None:
    text = _agents()
    line = _bullet(text, bullet)
    assert phrase in line
    root = _copy_agents(tmp_path, text.replace(line, line.replace(phrase, "as before")))
    assert check_agents.problems(root) != []


# ---- (2) one writer for the status doc ----


def test_lanes_never_edit_the_status_doc() -> None:
    line = _bullet(_agents(), "  - Status doc")
    assert "coordinator only" in line, line
    assert "lanes never edit" in line.lower(), line


def test_the_review_checklist_keeps_lane_prs_off_the_status_doc() -> None:
    line = _bullet(_agents(), "- [ ] **Docs updated:**")
    assert "touches no status-doc line" in line, line


# ---- (4) no temporary state in the status doc ----


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copy(ROOT / "HANDOFF.md", tmp_path / "HANDOFF.md")
    shutil.copytree(ROOT / "handoff", tmp_path / "handoff")
    (tmp_path / STATUS).parent.mkdir(parents=True)
    shutil.copy(ROOT / STATUS, tmp_path / STATUS)
    return tmp_path


def _add_section(root: Path, text: str) -> None:
    path = root / STATUS
    path.write_text(path.read_text(encoding="utf-8") + "\n" + text, encoding="utf-8")


def test_the_repo_status_doc_passes() -> None:
    assert check_handoff.state_problems(ROOT) == []


@pytest.mark.parametrize(
    "line",
    [
        "- **State (03.12.2026):** PR #9 in review.",
        "- **State:** built; PR #9 for review.",
        "- Waiting for the user's go.",
        "- Waits on MKC-8.",
        "- Merge pending.",
        "- Awaiting the deploy.",
        "- Under review in round 2.",
    ],
)
def test_a_state_word_in_a_ticket_section_fails(root: Path, line: str) -> None:
    _add_section(root, f"## A thing (MKC-9)\n\n{line}\n")
    found = check_handoff.problems(root)
    assert any(p.startswith(f"{STATUS}:") for p in found), found
    assert any(line.strip("- ") in p for p in found), found


def test_a_backticked_identifier_is_not_state(root: Path) -> None:
    _add_section(root, "## A thing (MKC-9)\n\n- the item moves to `pending_approval`.\n")
    assert check_handoff.problems(root) == []


def test_a_section_without_a_ticket_key_is_not_checked(root: Path) -> None:
    _add_section(root, "## Open items\n\n- Waits on the user.\n")
    assert check_handoff.problems(root) == []


def test_a_state_word_after_a_ticket_section_ends_is_not_checked(root: Path) -> None:
    _add_section(root, "## A thing (MKC-9)\n\n- Done.\n\n## Notes\n\n- pending\n")
    assert check_handoff.problems(root) == []


def test_a_missing_status_doc_is_reported(root: Path) -> None:
    (root / STATUS).unlink()
    assert f"{STATUS}: file missing" in check_handoff.problems(root)
