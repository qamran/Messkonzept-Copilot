"""MKC-334 (6, 7): AGENTS.md warns against the hook reinstall and names the PR-naming step.

(6) The installed `commit-msg` hook is the hand-written shell hook (MKC-246); running
`pre-commit install --hook-type commit-msg` moves it to `commit-msg.legacy`, which
pre-commit can't run on Windows (`/bin/sh` not found), and every commit fails.
(7) Naming the PR in the restart file needed a commit after the number existed, plus a
fresh gate run. MKC-396 (5) dropped that commit: ticket-flow step 4 names the gate, the
`--pr <n>` body check and the docs-only gate, and no PR-naming commit.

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


def test_ticket_flow_step_4_has_no_pr_naming_commit() -> None:
    """MKC-396 (5): no commit names the PR; the body is checked with `--pr <n>`."""
    step = _step_4((ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    assert "PR #<n>" not in step, step
    assert "pre_pr.sh" in step, step
    assert "--pr <n>" in step, step
    assert "docs-only" in step, step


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


def test_check_agents_catches_the_pr_naming_commit_back_in_step_4(tmp_path: Path) -> None:
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    step = _step_4(text)
    old = step + " Then name the PR: commit `PR #<n>` into the restart file."
    root = _copy(tmp_path, text.replace(step, old))
    assert check_agents.problems(root) != []


# ---- MKC-334 mutation pass (test agent): one check per fixture ----


def _agents() -> str:
    return (ROOT / "AGENTS.md").read_text(encoding="utf-8")


def test_check_agents_catches_an_install_line_next_to_the_warning(tmp_path: Path) -> None:
    """The warning stays, an old install line is added: still a problem."""
    root = _copy(tmp_path, _agents() + "\n" + OLD_HOOK_LINE + "\n")
    assert check_agents.problems(root) != []


def test_check_agents_catches_a_never_elsewhere_on_the_line(tmp_path: Path) -> None:
    """A "never" in another sentence of the same line does not warn against the install."""
    line = "- Never skip hooks. Install it with `uvx pre-commit install --hook-type commit-msg`."
    root = _copy(tmp_path, _agents() + "\n" + line + "\n")
    assert check_agents.problems(root) != []


def test_check_agents_catches_a_missing_warning(tmp_path: Path) -> None:
    text = _agents()
    assert text.count("pre-commit install") == 1
    root = _copy(tmp_path, text.replace("Never run `pre-commit install`", "Never run `pre-commit`"))
    assert check_agents.problems(root) != []


def test_check_agents_catches_a_missing_shell_hook(tmp_path: Path) -> None:
    text = _agents().replace("commit-msg.legacy", "another file").replace("/bin/sh", "shell")
    root = _copy(tmp_path, text)
    assert check_agents.problems(root) != []


@pytest.mark.parametrize("word", ["pre_pr.sh", "--pr <n>", "docs-only"])
def test_check_agents_catches_a_word_missing_from_step_4_only(tmp_path: Path, word: str) -> None:
    """The word is gone from step 4."""
    text = _agents()
    step = _step_4(text)
    assert word in step
    root = _copy(tmp_path, text.replace(step, step.replace(word, "it")))
    assert check_agents.problems(root) != []


# ---- MKC-334 review round 1: one narrow rule in every file that names the install ----

STATUS_DOC = "docs/241120261430-project-status.md"
HOOK_FILES = ["README.md", ".pre-commit-config.yaml", "scripts/commit_msg_hook.py", STATUS_DOC]


@pytest.mark.parametrize("rel", ["README.md", STATUS_DOC])
def test_readme_and_status_doc_do_not_tell_you_to_reinstall(rel: str) -> None:
    lines = _sentences((ROOT / rel).read_text(encoding="utf-8"))
    bad = [line for line in lines if "hook-type commit-msg" in line and not _warns(line)]
    assert bad == [], bad


@pytest.mark.parametrize("rel", ["README.md", STATUS_DOC])
def test_readme_and_status_doc_warn_against_the_commit_msg_install(rel: str) -> None:
    lines = _sentences((ROOT / rel).read_text(encoding="utf-8"))
    assert any("hook-type commit-msg" in line and _warns(line) for line in lines)


@pytest.mark.parametrize("rel", HOOK_FILES)
def test_check_agents_catches_an_unwarned_commit_msg_install(tmp_path: Path, rel: str) -> None:
    root = _copy(tmp_path, _agents())
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(
        "Install the hook with `uvx pre-commit install --hook-type commit-msg`.\n",
        encoding="utf-8",
    )
    assert check_agents.problems(root) != []


def test_check_agents_allows_a_plain_pre_commit_install(tmp_path: Path) -> None:
    """The narrow rule: a plain install writes only `.git/hooks/pre-commit` (no
    `default_install_hook_types` in the config), so README may name it."""
    root = _copy(tmp_path, _agents())
    (root / "README.md").write_text(
        "Install the local hooks with `uvx pre-commit install`.\n", encoding="utf-8"
    )
    assert check_agents.problems(root) == []


def test_the_config_installs_no_commit_msg_hook_by_default() -> None:
    text = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "default_install_hook_types" not in text
