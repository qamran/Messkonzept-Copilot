"""MKC-507, the test agent's mutation pass (ruling G-5): gap tests for the surviving mutants.

Each test is green on the real `scripts/check_containers.py` and red on the mutant it names:

- M4 (a continuation is seen only when the backslash ends the line, no blank after it): Docker
  takes `\\` plus trailing blanks as a continuation, so the blank line after it is dropped and
  the next line stays in the same RUN.
- M8 (a backslash inside double quotes escapes nothing): `echo "\\"\\""` is one quoted word, so the
  `#` after it starts the shell's comment and hides the rest of the RUN.
- M9 (quotes ignored by the comment reader): a `#` inside a quoted string is not a comment.
- M13 (`ASSIGNMENT` takes any word with `=`): only a plain `NAME=value` (a letter or `_` first,
  then letters, digits, `_`) is an environment prefix; `1X=y` or `a.b=1` is a command.
"""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_containers  # noqa: E402

APT_RUN = """\
RUN apt-get update \\
    && apt-get upgrade -y \\
    && apt-get install -y --no-install-recommends postgresql-client-17 \\
    && rm -rf /var/lib/apt/lists/*
"""
UPDATE = "apt-get update"
INSTALL = "apt-get install -y --no-install-recommends postgresql-client-17"
CLEAN = "rm -rf /var/lib/apt/lists/*"


def _run(*commands: str) -> str:
    return "RUN " + " \\\n    && ".join(commands) + "\n"


def _problems_with_run(tmp_path: Path, apt_run: str) -> list[str]:
    """backend_problems on the head Dockerfile with its apt RUN replaced by `apt_run`."""
    head = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert APT_RUN in head, "the real backend/Dockerfile no longer has the MKC-492 apt RUN"
    text = head.replace(APT_RUN, apt_run, 1)
    assert apt_run in text
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "Dockerfile").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "backend" / ".dockerignore", backend / ".dockerignore")
    return check_containers.backend_problems(tmp_path)


def _upgrade_problems(found: list[str]) -> list[str]:
    return [p for p in found if "upgrade" in p]


def test_blank_after_the_backslash_still_continues(tmp_path):
    # M4: `\` + a trailing blank is a continuation; the blank line after it is dropped.
    apt_run = (
        f"RUN {UPDATE} \\ \n\n    && apt-get upgrade -y \\\n    && {INSTALL} \\\n    && {CLEAN}\n"
    )
    assert _problems_with_run(tmp_path, apt_run) == []


def test_escaped_quotes_inside_double_quotes_do_not_hide_a_comment(tmp_path):
    # M8: `"\"\""` is one word; the `#` after it hides the apt commands from the shell.
    apt_run = _run('echo "\\"\\"" # note', UPDATE, "apt-get upgrade -y", INSTALL, CLEAN)
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), f"a RUN cut by a comment passed: {found}"


def test_hash_inside_a_quoted_string_with_blanks_is_not_a_comment(tmp_path):
    # M9: the `#` follows a blank but sits inside quotes, so the shell runs every command.
    apt_run = _run('echo "see # below"', UPDATE, "apt-get upgrade -y", INSTALL, CLEAN)
    assert _problems_with_run(tmp_path, apt_run) == []


@pytest.mark.parametrize(
    "upgrade",
    ["1X=y apt-get upgrade -y", "a.b=1 apt-get upgrade -y", "-x=1 apt-get upgrade -y"],
)
def test_a_word_with_equals_that_is_not_an_assignment_fails(tmp_path, upgrade):
    # M13: the shell runs such a word as the command, so the upgrade is not apt-get's.
    found = _problems_with_run(tmp_path, _run(UPDATE, upgrade, INSTALL, CLEAN))
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"
