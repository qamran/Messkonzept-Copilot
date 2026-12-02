"""MKC-334 (6, 7): AGENTS.md warns against the hook reinstall and names the PR-naming step.

(6) The installed `commit-msg` hook is the hand-written shell hook (MKC-246); running
`pre-commit install --hook-type commit-msg` moves it to `commit-msg.legacy`, which
pre-commit can't run on Windows (`/bin/sh` not found), and every commit fails.
(7) Naming the PR in the restart file needs a commit after the number exists, plus a
fresh gate run: ticket-flow step 4 says so.

`scripts/check_agents.py` (run by CI's `docs` job) holds both lines.
"""

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_agents  # noqa: E402

WARNINGS = ("never", "do not", "don't")
OLD_HOOK_LINE = (
    "- A `commit-msg` hook (`scripts/commit_msg_hook.py`, MKC-246) refuses a subject or "
    "`Refs:` line the pre-PR gate would refuse. Install it once per clone with "
    "`uvx pre-commit install --hook-type commit-msg`; every worktree shares it."
)


def _warns(line: str) -> bool:
    return any(w in line.lower() for w in WARNINGS)


def _sentences(text: str) -> list[str]:
    """Sentences and `;` clauses, so a "never" elsewhere on the line does not count."""
    return [s for line in text.splitlines() for s in re.split(r"(?<=[.;])\s+", line)]


def _step_4(text: str) -> str:
    start = text.index("## Ticket flow")
    end = text.index("\n## ", start + 1)
    section = text[start:end]
    first = section.index("\n4. ")
    last = section.index("\n5. ", first)
    return section[first:last]


# ---- (6) the hook ----


@pytest.mark.parametrize(
    "rel", ["AGENTS.md", "scripts/commit_msg_hook.py", ".pre-commit-config.yaml"]
)
def test_no_file_tells_you_to_reinstall_the_commit_msg_hook(rel: str) -> None:
    lines = _sentences((ROOT / rel).read_text(encoding="utf-8"))
    bad = [line for line in lines if "hook-type commit-msg" in line and not _warns(line)]
    assert bad == [], bad


def test_agents_md_warns_against_the_hook_reinstall() -> None:
    lines = _sentences((ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    assert any("pre-commit install" in line and _warns(line) for line in lines)


def test_agents_md_names_the_installed_shell_hook() -> None:
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "commit-msg.legacy" in text or "/bin/sh" in text


# ---- (7) the PR-naming step ----


def test_ticket_flow_step_4_names_the_pr_naming_step() -> None:
    step = _step_4((ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    assert "PR #<n>" in step, step
    assert "restart file" in step.lower(), step
    assert "pre_pr.sh" in step, step


# ---- check_agents.py holds both lines ----


def _copy(tmp_path: Path, text: str) -> Path:
    (tmp_path / "AGENTS.md").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "CLAUDE.md", tmp_path / "CLAUDE.md")
    return tmp_path


def test_check_agents_passes_on_the_repo() -> None:
    assert check_agents.problems(ROOT) == []


def test_check_agents_catches_the_old_hook_line(tmp_path: Path) -> None:
    lines = (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
    kept = [line for line in lines if "pre-commit install" not in line and "commit-msg" not in line]
    root = _copy(tmp_path, "\n".join([*kept, OLD_HOOK_LINE, ""]))
    assert check_agents.problems(root) != []


def test_check_agents_catches_a_step_4_without_the_pr_naming_step(tmp_path: Path) -> None:
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    root = _copy(tmp_path, text.replace("PR #<n>", "the PR"))
    assert check_agents.problems(root) != []
