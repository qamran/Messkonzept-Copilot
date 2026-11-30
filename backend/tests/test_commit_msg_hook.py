"""MKC-246: `scripts/commit_msg_hook.py` refuses a bad commit message before the commit exists.

The `Refs: qamra/...` typo reached a pushed branch three times; once pushed, only a force
push (refused) or a new branch could fix it. The hook applies `commit_report.py`'s rules
to the message file git passes to a `commit-msg` hook.
"""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "scripts" / "commit_msg_hook.py"
GOOD = "MKC-246: add the hook\n\nWhy.\n\nRefs: qamran/Messkonzept-Copilot#246\n"


def _run(tmp_path: Path, message: str) -> subprocess.CompletedProcess[str]:
    msg = tmp_path / "COMMIT_EDITMSG"
    msg.write_text(message, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(HOOK), str(msg)], capture_output=True, text=True, check=False
    )


def test_a_good_message_passes(tmp_path: Path) -> None:
    assert _run(tmp_path, GOOD).returncode == 0


def test_a_good_message_with_crlf_and_coauthor_passes(tmp_path: Path) -> None:
    message = GOOD.replace("\n", "\r\n") + "Co-Authored-By: X <x@example.com>\r\n"
    assert _run(tmp_path, message).returncode == 0


@pytest.mark.parametrize(
    "refs",
    [
        "Refs: qamra/Messkonzept-Copilot#246",  # the typo seen three times
        "Refs: qamran/Messkonzept-Copilot#",
        "Refs: qamran/messkonzept-copilot#246",
        "Refs: #246",
    ],
)
def test_a_bad_trailer_is_refused(tmp_path: Path, refs: str) -> None:
    done = _run(tmp_path, GOOD.replace("Refs: qamran/Messkonzept-Copilot#246", refs))
    assert done.returncode == 1
    assert refs in done.stdout + done.stderr


def test_a_missing_trailer_is_refused(tmp_path: Path) -> None:
    done = _run(tmp_path, "MKC-246: add the hook\n\nWhy.\n")
    assert done.returncode == 1


def test_two_trailers_are_refused(tmp_path: Path) -> None:
    done = _run(tmp_path, GOOD + "Refs: qamran/Messkonzept-Copilot#247\n")
    assert done.returncode == 1


def test_a_bad_subject_is_refused(tmp_path: Path) -> None:
    done = _run(tmp_path, GOOD.replace("MKC-246: add the hook", "add the hook"))
    assert done.returncode == 1


def test_git_comment_lines_are_ignored(tmp_path: Path) -> None:
    message = GOOD + "# Please enter the commit message\n# Refs: qamra/x#1\n"
    assert _run(tmp_path, message).returncode == 0


def test_a_merge_message_passes(tmp_path: Path) -> None:
    # The pre-PR gate skips merge commits; git's own merge messages must still work.
    assert _run(tmp_path, "Merge remote-tracking branch 'origin/main' into x\n").returncode == 0
    assert _run(tmp_path, "Merge pull request #1 from qamran/x\n").returncode == 0


def test_the_hook_is_configured_for_commit_msg() -> None:
    config = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "scripts/commit_msg_hook.py" in config
    assert "commit-msg" in config
