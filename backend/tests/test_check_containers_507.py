"""MKC-507: the upgrade rule's follow-ups from PR #504's review (round 2, comment 7455394710).

The issue's items (non-blocking notes 1-4) and the coordinator's ruling G-3 (lane brief,
07.12.2026):

1. Sense prefixes pass and simulate: `apt-get upgrade -y --with-simulate`, `--enable-simulate`,
   `--yes-simulate`, `--yes-s` (confirmed with apt in the backend image). Refuse them (or the
   development agent lists one in row 213 (4) with a reason).
2. A line continuation inside a word passes (`--simu\\` then `late`): the check joins with a space,
   Docker with nothing. Refuse it.
3. A shell comment inside a `RUN` passes (`RUN apt-get update # refresh \\` then the `&&` lines);
   a shell runs only the update. Refuse it.
4. `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y` and `env ... apt-get upgrade -y` are refused
   today: accept them (G-3), without opening a door for a simulated upgrade behind the prefix.

Pinned interface (no new names): `check_containers.backend_problems(root: Path) -> list[str]` on a
tmp root holding `backend/Dockerfile` (the head's, with its apt `RUN` replaced) and
`backend/.dockerignore`. A refused upgrade yields a problem line containing `upgrade` (as in
MKC-494 and MKC-497); an accepted one yields `[]`.

Not pinned here (questions for the coordinator): the other sense-prefix spellings
(`--with-dry-run`, `--enable-download-only`, `--yes-d`, ...), `--no-simulate`/`--disable-simulate`,
an `APT_CONFIG=...` prefix, `env` options (`-i`, `-u`, `--`), a prefixed `apt-get install`, and a
continuation line that is indented after the split word (the check strips leading whitespace).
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


def _upgrade_variant(tmp_path: Path, upgrade: str) -> list[str]:
    return _problems_with_run(tmp_path, _run(UPDATE, upgrade, INSTALL, CLEAN))


def _upgrade_problems(found: list[str]) -> list[str]:
    return [p for p in found if "upgrade" in p]


# --- guards: the head and the plain upgrade still pass (green today) ------------------------


def test_head_dockerfile_passes():
    assert check_containers.backend_problems(ROOT) == []


def test_plain_upgrade_passes(tmp_path):
    assert _upgrade_variant(tmp_path, "apt-get upgrade -y") == []


# --- item 1: sense prefixes that simulate are refused (red) ---------------------------------


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get upgrade -y --with-simulate",
        "apt-get upgrade -y --enable-simulate",
        "apt-get upgrade -y --yes-simulate",
        "apt-get upgrade -y --yes-s",
    ],
)
def test_sense_prefixed_simulate_fails(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"


# --- item 2: a continuation inside a word is joined as Docker joins it (red) ----------------

# Docker removes the backslash and the newline and nothing else, so `--simu\` + `late` at the
# start of the next line is the word `--simulate`.
SPLIT_SIMULATE = (
    "RUN apt-get update \\\n"
    "    && apt-get upgrade -y --simu\\\n"
    "late \\\n"
    f"    && {INSTALL} \\\n"
    f"    && {CLEAN}\n"
)
SPLIT_SHORT_S = (
    "RUN apt-get update \\\n"
    "    && apt-get upgrade -y -\\\n"
    "s \\\n"
    f"    && {INSTALL} \\\n"
    f"    && {CLEAN}\n"
)
SPLIT_SETTING = (
    "RUN apt-get update \\\n"
    "    && apt-get upgrade -y -o APT::Get::Simu\\\n"
    "late=true \\\n"
    f"    && {INSTALL} \\\n"
    f"    && {CLEAN}\n"
)


@pytest.mark.parametrize(
    "apt_run",
    [
        pytest.param(SPLIT_SIMULATE, id="split-simulate"),
        pytest.param(SPLIT_SHORT_S, id="split-short-s"),
        pytest.param(SPLIT_SETTING, id="split-o-setting"),
    ],
)
def test_continuation_inside_a_word_fails(tmp_path, apt_run):
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), f"a split simulate flag passed: {found}"


def test_unsplit_simulate_in_the_same_layout_fails(tmp_path):
    # Control (green today): the same RUN with `--simulate` unsplit is refused, so the red above
    # comes from the join, not from the fixture.
    apt_run = SPLIT_SIMULATE.replace("--simu\\\nlate", "--simulate")
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), found


# --- item 3: a shell comment inside a RUN cuts the commands after it (red) -------------------


@pytest.mark.parametrize(
    "apt_run",
    [
        pytest.param(
            f"RUN {UPDATE} # refresh \\\n"
            "    && apt-get upgrade -y \\\n"
            f"    && {INSTALL} \\\n"
            f"    && {CLEAN}\n",
            id="comment-after-update",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n"
            "    && apt-get upgrade -y # security fixes \\\n"
            f"    && {INSTALL} \\\n"
            f"    && {CLEAN}\n",
            id="comment-after-upgrade",
        ),
        pytest.param(
            f"RUN {UPDATE} #refresh \\\n"
            "    && apt-get upgrade -y \\\n"
            f"    && {INSTALL} \\\n"
            f"    && {CLEAN}\n",
            id="comment-without-space-after-hash",
        ),
    ],
)
def test_shell_comment_inside_the_run_fails(tmp_path, apt_run):
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), f"a RUN whose shell runs only part of it passed: {found}"


def test_whole_line_dockerfile_comment_inside_the_run_passes(tmp_path):
    # Guard (green today): Docker drops a whole-line `#` comment between continuation lines, so
    # the shell still runs every command. A fix for item 3 must not refuse it.
    apt_run = (
        f"RUN {UPDATE} \\\n"
        "# Debian's security updates (MKC-492)\n"
        "    && apt-get upgrade -y \\\n"
        f"    && {INSTALL} \\\n"
        f"    && {CLEAN}\n"
    )
    assert _problems_with_run(tmp_path, apt_run) == []


# --- item 4: an environment prefix on the upgrade is accepted (red) --------------------------


@pytest.mark.parametrize(
    "upgrade",
    [
        "DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
        "env DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
        "DEBIAN_FRONTEND=noninteractive apt-get -y dist-upgrade",
    ],
)
def test_environment_prefixed_upgrade_passes(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert found == [], f"{upgrade!r} was refused: {found}"


@pytest.mark.parametrize(
    "upgrade",
    [
        "DEBIAN_FRONTEND=noninteractive apt-get upgrade -y -s",
        "env DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --simulate",
        "DEBIAN_FRONTEND=noninteractive apt-get -o APT::Get::Simulate=true upgrade -y",
        "DEBIAN_FRONTEND=noninteractive apt-get install -y upgrade",
        "echo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
        "env DEBIAN_FRONTEND=noninteractive echo apt-get upgrade -y",
    ],
)
def test_environment_prefix_does_not_hide_a_false_upgrade(tmp_path, upgrade):
    # Guard (green today for a different reason: the first word is not `apt-get`); it must stay
    # refused once prefixes are accepted.
    found = _upgrade_variant(tmp_path, upgrade)
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"
