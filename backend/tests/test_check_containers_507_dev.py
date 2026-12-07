"""MKC-507, the development agent's own cases: the coordinator's rulings G-6 to G-10 (07.12.2026).

The red tests (`test_check_containers_507.py`) left these spellings open; the rulings settle them:

- G-10 (item 2): continuation lines are joined the way Docker joins them. The backslash and the
  newline go, nothing is added, and the next line's leading whitespace stays, so an indented next
  line starts a new word. A whole-line comment between continuation lines is dropped.
- Item 3: the shell's comment (a `#` that starts a word outside quotes) cuts the joined `RUN`; a
  `#` inside quotes or inside a word is not a comment.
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


def _upgrade_variant(tmp_path: Path, upgrade: str) -> list[str]:
    return _problems_with_run(tmp_path, _run(UPDATE, upgrade, INSTALL, CLEAN))


def _upgrade_problems(found: list[str]) -> list[str]:
    return [p for p in found if "upgrade" in p]


# --- G-10: the Docker-style join ------------------------------------------------------------


def test_indented_next_line_starts_a_new_word(tmp_path):
    # `upgrade\` + `    -y`: Docker keeps the indent, so the words are `upgrade` and `-y`.
    apt_run = (
        f"RUN {UPDATE} \\\n"
        "    && apt-get upgrade\\\n"
        "    -y \\\n"
        f"    && {INSTALL} \\\n"
        f"    && {CLEAN}\n"
    )
    assert _problems_with_run(tmp_path, apt_run) == []


def test_indented_next_line_does_not_hide_a_refused_flag(tmp_path):
    # `--simulate\` + `    -q`: two words, so `--simulate` is still refused (a join that drops
    # the indent would read `--simulate-q`, an unknown word, and pass).
    apt_run = (
        f"RUN {UPDATE} \\\n"
        "    && apt-get upgrade -y --simulate\\\n"
        "    -q \\\n"
        f"    && {INSTALL} \\\n"
        f"    && {CLEAN}\n"
    )
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), found


@pytest.mark.parametrize("comment", ["# a note", "    # an indented note"])
def test_whole_line_comment_inside_a_split_word_is_dropped(tmp_path, comment):
    # Docker drops the comment line, so `--simu\` + comment + `late` is `--simulate`.
    apt_run = (
        f"RUN {UPDATE} \\\n"
        "    && apt-get upgrade -y --simu\\\n"
        f"{comment}\n"
        "late \\\n"
        f"    && {INSTALL} \\\n"
        f"    && {CLEAN}\n"
    )
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), found


# --- item 3: only a real shell comment cuts the RUN ------------------------------------------


def test_comment_after_the_last_command_passes(tmp_path):
    # Every command runs before the comment starts.
    apt_run = _run(UPDATE, "apt-get upgrade -y", INSTALL, CLEAN + " # done")
    assert _problems_with_run(tmp_path, apt_run) == []


@pytest.mark.parametrize("quoted", ["'# not a comment'", '"# not a comment"'])
def test_hash_inside_quotes_is_not_a_comment(tmp_path, quoted):
    apt_run = _run(UPDATE, f"echo {quoted}", "apt-get upgrade -y", INSTALL, CLEAN)
    assert _problems_with_run(tmp_path, apt_run) == []


def test_hash_inside_a_word_is_not_a_comment(tmp_path):
    # `lists/*#x` is one word (another path), so the lists' removal is not there.
    apt_run = _run(UPDATE, "apt-get upgrade -y", INSTALL, CLEAN + "#x")
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), found


def test_comment_right_after_an_operator_cuts_the_run(tmp_path):
    # `&&#` : the `#` starts a word after the operator, so the shell reads a comment there.
    apt_run = (
        f"RUN {UPDATE} &&# refresh \\\n"
        "    && apt-get upgrade -y \\\n"
        f"    && {INSTALL} \\\n"
        f"    && {CLEAN}\n"
    )
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), found


# --- item 1, G-6 and G-7: a sense prefix on a refused flag is refused -----------------------


@pytest.mark.parametrize(
    "flag",
    [
        # G-6: `--with-`, `--enable-`, `--yes-` on the other no-op options and short letters.
        "--with-dry-run",
        "--enable-download-only",
        "--yes-d",
        "--with-no-act",
        "--yes-just-print",
        "--enable-recon",
        "--with-print-uris",
        "--yes-s=true",
        "--YES-SIMULATE",
        # G-7: the negating prefixes are refused too (fail closed).
        "--no-simulate",
        "--disable-simulate",
        "--without-simulate",
        "--no-s",
        "--disable-download-only",
        # apt reads any word before the first dash as the sense (true, on, off, 1, ...).
        "--true-simulate",
        "--on-s",
        "--off-simulate",
        "--1-simulate",
        "--0-d",
        "--anything-dry-run",
    ],
)
def test_sense_prefixed_refused_flag_fails(tmp_path, flag):
    found = _upgrade_variant(tmp_path, f"apt-get upgrade -y {flag}")
    assert _upgrade_problems(found), f"{flag!r} passed: {found}"


@pytest.mark.parametrize("flag", ["--with-new-pkgs", "--no-install-recommends", "--yes-y"])
def test_sense_prefix_on_another_option_passes(tmp_path, flag):
    # Only a prefix on a refused flag is refused; apt's real options keep passing.
    assert _upgrade_variant(tmp_path, f"apt-get upgrade -y {flag}") == []


# --- item 4, G-8 and G-9: which environment prefixes the upgrade may carry ------------------


@pytest.mark.parametrize(
    "upgrade",
    [
        "LC_ALL=C apt-get upgrade -y",
        "DEBIAN_FRONTEND=noninteractive LC_ALL=C apt-get upgrade -y",
        "env DEBIAN_FRONTEND=noninteractive LC_ALL=C apt-get upgrade -y",
        "env 'DEBIAN_FRONTEND=noninteractive' apt-get upgrade -y",
        # `env` with no assignment changes nothing, so it is accepted too.
        "env apt-get upgrade -y",
    ],
)
def test_plain_assignment_prefix_passes(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert found == [], f"{upgrade!r} was refused: {found}"


@pytest.mark.parametrize(
    "upgrade",
    [
        # G-8: APT_CONFIG points apt at another config file, which can simulate.
        "APT_CONFIG=/tmp/sim.conf apt-get upgrade -y",
        "env APT_CONFIG=/tmp/sim.conf apt-get upgrade -y",
        "DEBIAN_FRONTEND=noninteractive APT_CONFIG=/tmp/sim.conf apt-get upgrade -y",
        "env DEBIAN_FRONTEND=noninteractive APT_CONFIG=/tmp/sim.conf apt-get upgrade -y",
        # G-9: any `env` option is refused.
        "env -i apt-get upgrade -y",
        "env -i DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
        "env -u PATH apt-get upgrade -y",
        "env -- apt-get upgrade -y",
        "env --ignore-environment apt-get upgrade -y",
        "env DEBIAN_FRONTEND=noninteractive -i apt-get upgrade -y",
        # A prefix value is not a flag of apt-get: `-y` must be apt-get's own word.
        "OPTS=-y apt-get upgrade",
    ],
)
def test_refused_prefix_fails(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"


def test_prefixed_install_keeps_todays_refusal(tmp_path):
    # G-9: the prefix is read only on the upgrade; the install step is unchanged.
    install = "DEBIAN_FRONTEND=noninteractive " + INSTALL
    found = _problems_with_run(tmp_path, _run(UPDATE, "apt-get upgrade -y", install, CLEAN))
    assert _upgrade_problems(found), found


# --- G-10 and item 3: blank continuation lines and backslash escapes ------------------------


def test_blank_continuation_line_is_dropped(tmp_path):
    # Docker skips an empty line inside a continuation, so the RUN goes on after it.
    apt_run = (
        f"RUN {UPDATE} \\\n    && apt-get upgrade -y \\\n\n    && {INSTALL} \\\n    && {CLEAN}\n"
    )
    assert _problems_with_run(tmp_path, apt_run) == []


def test_escaped_quote_does_not_hide_a_comment(tmp_path):
    # `\"` is a plain character, so `#` after it starts a comment that hides the upgrade.
    apt_run = _run(UPDATE, 'echo \\" # \\"', "apt-get upgrade -y", INSTALL, CLEAN)
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), found


def test_hash_after_an_escaped_blank_is_not_a_comment(tmp_path):
    # `a\ #b` is one word for the shell, so nothing is cut.
    apt_run = _run(UPDATE, "echo a\\ #b", "apt-get upgrade -y", INSTALL, CLEAN)
    assert _problems_with_run(tmp_path, apt_run) == []
