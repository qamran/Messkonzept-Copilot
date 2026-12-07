"""MKC-507, PR #554 review round 3 (FAIL, comment 7477872452): the coordinator's ruling G-24.

R3-1: `_shell_control` deletes each `[n]>&n` / `[n]<&n` redirection before it removes `&&`, so
two `&` that stand apart in the `RUN`, with a redirection between them, become adjacent and are
read as `&&`: `apt-get update &>&1& true` backgrounds the update but passes. G-24: a redirection
between two `&` keeps them apart (it becomes a space, not nothing), so each spelling below holds
a single `&` and is refused, as row 253 (3) says.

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
TAIL = f" \\\n    && {UPGRADE} \\\n    && wait \\\n    && {INSTALL} \\\n    && {CLEAN}\n"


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


# --- R3-1: a redirection between two `&` in the update (red) ---------------------------------
# The reviewer's layout: the first step, then the upgrade, `wait`, the install and the `rm`.


@pytest.mark.parametrize(
    "update",
    [
        "apt-get update &>&1& true",
        "apt-get update &2>&1& true",
        "apt-get update &<&0& true",
        "apt-get update &0<&0& true",
        "apt-get update &1>&2& true",
        "apt-get update &2>&1>&2& true",
        "apt-get update &>&1&>&1&>&1& true",
        "apt-get update &>&1&true",
    ],
)
def test_redirection_between_two_ampersands_in_the_update_fails(tmp_path, update):
    found = _problems_with_run(tmp_path, _run(update, UPGRADE, "wait", INSTALL, CLEAN))
    assert _upgrade_problems(found), f"{update!r} passed: {found}"


@pytest.mark.parametrize(
    "first",
    [
        pytest.param("RUN apt-get update &>&1\\\n& true", id="split-after-redirection"),
        pytest.param("RUN apt-get update &\\\n>&1& true", id="split-before-redirection"),
    ],
)
def test_redirection_between_two_ampersands_over_a_continuation_fails(tmp_path, first):
    found = _problems_with_run(tmp_path, first + TAIL)
    assert _upgrade_problems(found), f"{first!r} passed: {found}"


# --- R3-1 siblings: the same shape on the upgrade (red) --------------------------------------


@pytest.mark.parametrize(
    "commands",
    [
        pytest.param((UPDATE, "A=1&>&1& apt-get upgrade -y", INSTALL, CLEAN), id="assignment"),
        pytest.param((UPDATE, UPGRADE + " &>&1& true", INSTALL, CLEAN), id="upgrade-and-true"),
        pytest.param((UPDATE, UPGRADE + " &2>&1&", "wait", INSTALL, CLEAN), id="upgrade-dup"),
        pytest.param((UPDATE, UPGRADE + " &>&1&", "wait", INSTALL, CLEAN), id="upgrade-and"),
    ],
)
def test_redirection_between_two_ampersands_on_the_upgrade_fails(tmp_path, commands):
    found = _problems_with_run(tmp_path, _run(*commands))
    assert _upgrade_problems(found), f"{commands!r} passed: {found}"


# --- round 3 controls: refused at round 3's head (green; stay refused) -----------------------


@pytest.mark.parametrize(
    "update",
    [
        "apt-get update & >&1 & true",
        "apt-get update &>&1 & true",
        'apt-get update &>&1""& true',
        'apt-get update &>&"1"& true',
        "apt-get update & true",
        "apt-get update >/dev/null&2>&1",
    ],
)
def test_round_3_controls_stay_refused(tmp_path, update):
    found = _problems_with_run(tmp_path, _run(update, UPGRADE, "wait", INSTALL, CLEAN))
    assert _upgrade_problems(found), f"{update!r} passed: {found}"


# --- guards: the real Dockerfile and accepted redirections (green; stay accepted) ------------


def test_head_dockerfile_passes():
    assert check_containers.backend_problems(ROOT) == []


@pytest.mark.parametrize(
    "apt_run",
    [
        pytest.param(_run(UPDATE, UPGRADE + " 2>&1", INSTALL, CLEAN), id="dup-stderr"),
        pytest.param(_run(UPDATE, UPGRADE + " 1>&2", INSTALL, CLEAN), id="dup-stdout"),
        pytest.param(_run(UPDATE, UPGRADE + " >&2", INSTALL, CLEAN), id="to-stderr"),
        pytest.param(_run(UPDATE, UPGRADE + " <&0", INSTALL, CLEAN), id="dup-stdin"),
        pytest.param(_run(UPDATE, UPGRADE + " >/dev/null 2>&1", INSTALL, CLEAN), id="null-dup"),
        pytest.param(_run(UPDATE + " >/dev/null 2>&1", UPGRADE, INSTALL, CLEAN), id="update-null"),
        pytest.param(f"RUN {UPDATE} >&2 && {UPGRADE} && {INSTALL} && {CLEAN}\n", id="dup-and"),
        pytest.param(f"RUN {UPDATE} 2>&1&& {UPGRADE} && {INSTALL} && {CLEAN}\n", id="glued-and"),
        pytest.param(_run("set -eux", UPDATE, UPGRADE, INSTALL, "apt-get clean", CLEAN), id="set"),
    ],
)
def test_accepted_redirection_still_passes(tmp_path, apt_run):
    found = _problems_with_run(tmp_path, apt_run)
    assert found == [], f"an accepted form was refused: {found}"
