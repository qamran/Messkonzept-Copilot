"""MKC-507, PR #554 review round 2 (FAIL, comment 7475720833): the coordinator's ruling G-23.

R2-1: `_shell_control` drops quoted and escaped text first and only then removes `&&` and the
`[n]>&n` redirections, so characters that stand apart in the `RUN` are read as one operator:
`apt-get update &""& true` holds a single `&` (the update goes to the background), but reads as
`&&`. G-23: operators are read as they stand in the RUN's raw text, tracking quotes and escapes
in one pass. Two `&` are `&&` only when adjacent there; a `[n]>&n` / `[n]<&n` redirection only
when its characters are adjacent there. Quoted or escaped text between two control characters
keeps them apart, so each spelling below holds a single `&` and is refused.

Same fixture and pinned interface as the other MKC-507 files: `backend_problems` on the head
Dockerfile with its apt `RUN` replaced; a refusal is a problem line containing `upgrade`, an
accepted form is `[]`.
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
UPGRADE = "apt-get upgrade -y"
INSTALL = "apt-get install -y --no-install-recommends postgresql-client-17"
CLEAN = "rm -rf /var/lib/apt/lists/*"


def _run(*commands: str) -> str:
    """One RUN with its commands joined by `&&` over backslash continuations."""
    return "RUN " + " \\\n    && ".join(commands) + "\n"


def _head() -> str:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert APT_RUN in text, "the real backend/Dockerfile no longer has the MKC-492 apt RUN"
    return text


def _problems_with_run(tmp_path: Path, apt_run: str) -> list[str]:
    """backend_problems on the head Dockerfile with its apt RUN replaced by `apt_run`."""
    text = _head().replace(APT_RUN, apt_run, 1)
    assert apt_run in text, "the replacement RUN is not in the written Dockerfile"
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "Dockerfile").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "backend" / ".dockerignore", backend / ".dockerignore")
    return check_containers.backend_problems(tmp_path)


def _upgrade_problems(found: list[str]) -> list[str]:
    return [p for p in found if "upgrade" in p]


# --- R2-1: a single `&` split from another by quoted or escaped text, in the update (red) ---
# The reviewer's layout: the first step, then the upgrade, `wait`, the install and the `rm`. In
# dash the update runs in the background, the upgrade finds no lists and installs nothing.


@pytest.mark.parametrize(
    "update",
    [
        # R2-1's four spellings.
        'apt-get update &""& true',
        "apt-get update &''& true",
        "apt-get update &\\ & true",
        "apt-get update >'/dev/null'&2>&1",
        # The same split with other quotes, and a split `[n]>&n` / `[n]<&n`.
        'apt-get update >"/dev/null"&2>&1',
        'apt-get update >""&1',
        "apt-get update 2>''&1",
        "apt-get update <''&0",
    ],
)
def test_split_ampersand_in_the_update_fails(tmp_path, update):
    found = _problems_with_run(tmp_path, _run(update, UPGRADE, "wait", INSTALL, CLEAN))
    assert _upgrade_problems(found), f"{update!r} passed: {found}"


# --- note 2: the split `&` glued to an assignment prefix (red) -------------------------------


@pytest.mark.parametrize("upgrade", ['A=1&""& apt-get upgrade -y', "A=1&''& apt-get upgrade -y"])
def test_split_ampersand_after_an_assignment_fails(tmp_path, upgrade):
    found = _problems_with_run(tmp_path, _run(UPDATE, upgrade, INSTALL, CLEAN))
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"


# --- note 3 and the upgrade's own tail: a split `&` after the upgrade (red) ------------------


@pytest.mark.parametrize(
    "commands",
    [
        pytest.param((UPDATE, UPGRADE + " >'f'&1", INSTALL, CLEAN), id="note-3-quoted-file"),
        pytest.param((UPDATE, UPGRADE + ' >""&1', INSTALL, CLEAN), id="empty-quoted-file"),
        pytest.param((UPDATE, UPGRADE + ' &""& true', INSTALL, CLEAN), id="upgrade-split-and"),
        pytest.param((UPDATE, UPGRADE + ' &""&', "wait", INSTALL, CLEAN), id="upgrade-then-wait"),
    ],
)
def test_split_ampersand_after_the_upgrade_fails(tmp_path, commands):
    found = _problems_with_run(tmp_path, _run(*commands))
    assert _upgrade_problems(found), f"{commands!r} passed: {found}"


# --- controls: split spellings refused today for another reason (green; stay refused) --------


@pytest.mark.parametrize(
    "update",
    [
        'apt-get update |""| true',
        'apt-get update & ""& true',
        'apt-get update &"">/dev/null',
        "apt-get update >\\/dev/null&2>&1",
    ],
)
def test_split_operator_refused_today_stays_refused(tmp_path, update):
    found = _problems_with_run(tmp_path, _run(update, UPGRADE, "wait", INSTALL, CLEAN))
    assert _upgrade_problems(found), f"{update!r} passed: {found}"


# --- guards: adjacent operators and plain `&` text stay accepted (green today) ---------------


def test_head_dockerfile_passes():
    assert check_containers.backend_problems(ROOT) == []


@pytest.mark.parametrize(
    "apt_run",
    [
        pytest.param(_run(UPDATE, UPGRADE, INSTALL, CLEAN), id="adjacent-and"),
        pytest.param(f"RUN {UPDATE} && {UPGRADE} && {INSTALL} && {CLEAN}\n", id="one-line"),
        # Docker joins `&\` + `&` at column 0 into `&&` before the shell sees the RUN.
        pytest.param(
            f"RUN {UPDATE} &\\\n& {UPGRADE} \\\n    && {INSTALL} \\\n    && {CLEAN}\n",
            id="and-split-by-a-docker-continuation",
        ),
        pytest.param(_run(UPDATE, UPGRADE + " 2>&1", INSTALL, CLEAN), id="dup-stderr"),
        pytest.param(_run(UPDATE, UPGRADE + " >/dev/null 2>&1", INSTALL, CLEAN), id="null-dup"),
        pytest.param(_run(UPDATE + " >/dev/null 2>&1", UPGRADE, INSTALL, CLEAN), id="update-null"),
        pytest.param(_run(UPDATE, UPGRADE + " >&2", INSTALL, CLEAN), id="to-stderr"),
        pytest.param(_run(UPDATE, UPGRADE + " <&0", INSTALL, CLEAN), id="dup-stdin"),
        # A quoted or escaped `&` is plain text.
        pytest.param(_run(UPDATE, 'echo "&"', UPGRADE, INSTALL, CLEAN), id="quoted-ampersand"),
        pytest.param(_run(UPDATE, "echo 'a&b'", UPGRADE, INSTALL, CLEAN), id="quoted-a-and-b"),
        pytest.param(_run(UPDATE, "echo \\&\\&", UPGRADE, INSTALL, CLEAN), id="escaped-and"),
        pytest.param(_run(UPDATE, UPGRADE + " >\\&1", INSTALL, CLEAN), id="file-named-and-1"),
    ],
)
def test_adjacent_operator_or_plain_ampersand_passes(tmp_path, apt_run):
    found = _problems_with_run(tmp_path, apt_run)
    assert found == [], f"an accepted form was refused: {found}"
