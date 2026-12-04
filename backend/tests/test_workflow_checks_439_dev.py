"""MKC-439 item 1, the development agent's cases beside the red tests.

Coordinator answer 7: `git init ... /tmp/rangetest > /dev/null` is accepted now (the rule
reads the command's operands, not its last word). Also pinned: other redirect spellings, the
`--separate-git-dir` value, a later command on the line, and `|| true` is not a pipe.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

from tests.test_workflow_checks_439_gaps import _init_problems  # noqa: E402


@pytest.mark.parametrize(
    "init",
    [
        "git init -q -b main /tmp/rangetest > /dev/null",
        "git init -q -b main /tmp/rangetest >/dev/null 2>&1",
        "git init -q -b main /tmp/rangetest &> /dev/null",
        "git init -q --initial-branch main /tmp/rangetest",
        "git init -q --separate-git-dir /tmp/x /tmp/rangetest",
        "git init -q --separate-git-dir=/tmp/x /tmp/rangetest",
        "git init -q /tmp/rangetest && cd /tmp/rangetest",
    ],
)
def test_a_tmp_target_with_redirects_or_options_is_accepted(init: str) -> None:
    assert _init_problems(init) == []


@pytest.mark.parametrize(
    "init",
    [
        "git init -q /tmp/a /tmp/b",
        "git init -q --separate-git-dir /home/x /tmp/rangetest",
        "git init -q . && echo /tmp/rangetest",
        "git init -q",
    ],
)
def test_a_wrong_target_or_git_dir_is_named(init: str) -> None:
    assert _init_problems(init), init


def test_or_true_after_an_install_is_not_a_pipe() -> None:
    line = "if timeout -k 10s 5m npm install --global --ignore-scripts vercel@65.14.0 || true; then"
    assert not check_workflows.VERCEL_CLI_PIPE.search(line)
