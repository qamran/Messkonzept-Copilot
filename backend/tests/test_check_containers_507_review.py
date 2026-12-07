"""MKC-507, PR #554 review round 1 (FAIL, comment 7474307611): the coordinator's G-18 to G-21.

- G-18 (F1, F4, note 1). In the apt `RUN`, after the join and the comment cut, any unquoted shell
  control text other than `&&` is refused: `||`, `|`, `;`, a single `&`, `(`, `)`, a backtick
  and `$(`. Quoted text stays accepted. Redirections (`<`, `>`) stay accepted.
- G-19 (F2). The empty sense word is refused: `---<flag>` on any refused flag (`---simulate`,
  `---s`, `---recon`, `---d`); apt skips to the first dash after `--`, so `---s` is `-s`.
- G-20 (F3). Every option that turns off downloading is refused: any sense word on `download`,
  `--download=<anything>`, and `--fix-missing` / `-m` on the upgrade line (fail closed).
- G-21 (note 2). G-11 reads `APT_CONFIG` after shell quote removal: `APT_'CONFIG'` and
  `APT_"CONFIG"` are refused too.

Pinned interface (as in the other MKC-507 files): `check_containers.backend_problems(root)` on a
tmp root holding `backend/Dockerfile` (the head's, with its apt `RUN` replaced) and
`backend/.dockerignore`. A refused upgrade gives a problem line containing `upgrade`; an
`APT_CONFIG` refusal gives one containing `APT_CONFIG`; an accepted form gives `[]`.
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
# G-18's control text: none of it may be in the head Dockerfile's apt RUN.
CONTROL_TEXT = ["||", "|", ";", "&", "(", ")", "`", "$("]


def _run(*commands: str) -> str:
    """One RUN with its commands joined by `&&` over backslash continuations."""
    return "RUN " + " \\\n    && ".join(commands) + "\n"


def _head() -> str:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert APT_RUN in text, "the real backend/Dockerfile no longer has the MKC-492 apt RUN"
    return text


def _problems(tmp_path: Path, text: str) -> list[str]:
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "Dockerfile").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "backend" / ".dockerignore", backend / ".dockerignore")
    return check_containers.backend_problems(tmp_path)


def _problems_with_run(tmp_path: Path, apt_run: str) -> list[str]:
    """backend_problems on the head Dockerfile with its apt RUN replaced by `apt_run`."""
    text = _head().replace(APT_RUN, apt_run, 1)
    assert apt_run in text, "the replacement RUN is not in the written Dockerfile"
    return _problems(tmp_path, text)


def _upgrade_variant(tmp_path: Path, upgrade: str) -> list[str]:
    return _problems_with_run(tmp_path, _run(UPDATE, upgrade, INSTALL, CLEAN))


def _upgrade_problems(found: list[str]) -> list[str]:
    return [p for p in found if "upgrade" in p]


def _apt_config_problems(found: list[str]) -> list[str]:
    return [p for p in found if "APT_CONFIG" in p]


# --- guards: the head passes and uses none of G-18's control text (green today) -------------


def test_head_dockerfile_passes():
    assert check_containers.backend_problems(ROOT) == []


def test_head_apt_run_uses_no_control_text():
    # The apt RUN of the head joins its commands with `&&` only, so G-18 changes nothing there.
    rest = APT_RUN.replace("&&", "")
    assert _head().count(APT_RUN) == 1
    assert [t for t in CONTROL_TEXT if t in rest] == []


# --- G-18, F1: an operator glued to an assignment prefix is no plain assignment (red) -------


@pytest.mark.parametrize(
    "upgrade",
    [
        # F1's four false passes: the shell skips the upgrade (exit 0).
        "A=1|| apt-get upgrade -y",
        "env A=1|| apt-get upgrade -y",
        "A=1 env B=2|| apt-get upgrade -y",
        "A=1|true apt-get upgrade -y",
        # F1's other spellings: the shell runs the upgrade, but G-18 refuses `;` and `&` anyway.
        "A=1; apt-get upgrade -y",
        "A=1& apt-get upgrade -y",
        # A command substitution in the value (`$(` and a backtick).
        "A=$(false) apt-get upgrade -y",
        "A=`false` apt-get upgrade -y",
    ],
)
def test_control_text_in_the_prefix_fails(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"


# --- G-18, note 1: the upgrade's own tail is read (red) -------------------------------------
# Controls (green today, refused for another reason: the glued or `;` word is not apt's): the
# spellings without blanks and `; true`. They must stay refused.


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get upgrade -y || true",
        "apt-get upgrade -y||true",
        "apt-get upgrade -y | cat",
        "apt-get upgrade -y|cat",
        "apt-get upgrade -y &",
        "apt-get upgrade -y; true",
        "apt-get upgrade -y;true",
        "A=1 apt-get upgrade -y || true",
        "A=1 apt-get upgrade -y | cat",
        "A=1 apt-get upgrade -y &",
        "DEBIAN_FRONTEND=noninteractive apt-get upgrade -y || true",
        # dash has no `&>`: it reads `&` (the upgrade goes to the background) then `>/dev/null`.
        "apt-get upgrade -y &>/dev/null",
    ],
)
def test_control_text_after_the_upgrade_fails(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"


# --- G-18: control text anywhere else in the apt RUN (red) ----------------------------------
# Controls (green today, the steps are not found in order): `;` and `&` between commands, the
# subshells and `true || apt-get update`. They must stay refused.


@pytest.mark.parametrize(
    "commands",
    [
        pytest.param((UPDATE + " || true", UPGRADE, INSTALL, CLEAN), id="update-or-true"),
        pytest.param(
            (UPDATE + " | tee /tmp/update.log", UPGRADE, INSTALL, CLEAN), id="update-pipe"
        ),
        pytest.param((UPDATE + "; " + UPGRADE, INSTALL, CLEAN), id="semicolon-between"),
        pytest.param((UPDATE + " & " + UPGRADE, INSTALL, CLEAN), id="single-ampersand-between"),
        pytest.param((UPDATE, UPGRADE, INSTALL + " || true", CLEAN), id="install-or-true"),
        pytest.param((UPDATE, UPGRADE, INSTALL + " | cat", CLEAN), id="install-pipe"),
        pytest.param((UPDATE, "(apt-get upgrade -y)", INSTALL, CLEAN), id="subshell"),
        pytest.param((UPDATE, "( apt-get upgrade -y )", INSTALL, CLEAN), id="subshell-spaced"),
        pytest.param((UPDATE, "echo $(true)", UPGRADE, INSTALL, CLEAN), id="dollar-paren"),
        pytest.param((UPDATE, "echo `true`", UPGRADE, INSTALL, CLEAN), id="backtick"),
        pytest.param(("true || " + UPDATE, UPGRADE, INSTALL, CLEAN), id="or-before-update"),
    ],
)
def test_control_text_elsewhere_in_the_apt_run_fails(tmp_path, commands):
    found = _problems_with_run(tmp_path, _run(*commands))
    assert _upgrade_problems(found), f"{commands!r} passed: {found}"


# --- G-18, F4: a shell comment inside a backtick substitution (red) -------------------------


@pytest.mark.parametrize(
    "apt_run",
    [
        # F4 as the reviewer wrote it: dash runs only the update (exit 0).
        pytest.param(
            f"RUN {UPDATE} && true `# && {UPGRADE} && {INSTALL} && {CLEAN} && true`\n",
            id="backtick-comment",
        ),
        pytest.param(
            f"RUN {UPDATE} && true `# && {UPGRADE} && {INSTALL} && {CLEAN} && true #`\n",
            id="backtick-comment-closed-by-hash",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n"
            f"    && true `# \\\n"
            f"    && {UPGRADE} \\\n"
            f"    && {INSTALL} \\\n"
            f"    && {CLEAN} && true`\n",
            id="backtick-comment-over-continuations",
        ),
    ],
)
def test_comment_inside_a_backtick_fails(tmp_path, apt_run):
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), f"a RUN whose shell runs only the update passed: {found}"


# --- G-18: a backtick or `$(` inside double quotes is still a substitution (red) -----------
# Not named by the ruling: the shell expands `...` and $(...) inside double quotes, so a comment
# in them hides the rest of the RUN as in F4 (`sh -c` with echo prints only UPDATE, exit 0).
# "Quoted text stays accepted" therefore means single quotes for these two (question for the
# coordinator, raised with these tests).


@pytest.mark.parametrize(
    "apt_run",
    [
        pytest.param(
            f'RUN {UPDATE} && true "`# " && {UPGRADE} && {INSTALL} && {CLEAN} && true " `"\n',
            id="backtick-in-double-quotes",
        ),
        pytest.param(
            f'RUN {UPDATE} && true "$(# " && {UPGRADE} && {INSTALL} && {CLEAN} && true " )"\n',
            id="dollar-paren-in-double-quotes",
        ),
    ],
)
def test_substitution_inside_double_quotes_fails(tmp_path, apt_run):
    found = _problems_with_run(tmp_path, apt_run)
    assert _upgrade_problems(found), f"a RUN whose shell runs only the update passed: {found}"


# --- G-18 guards: quoted text, redirections and other RUNs stay accepted (green today) -------


@pytest.mark.parametrize(
    "quoted",
    [
        "echo 'a|b'",
        'echo "a|b"',
        "echo 'a||b'",
        "echo 'a;b'",
        'echo "a;b"',
        "echo 'a&b'",
        'echo "a&b"',
        "echo '(x)'",
        "echo '$(x)'",
        "echo '`x`'",
    ],
)
def test_quoted_control_text_passes(tmp_path, quoted):
    found = _problems_with_run(tmp_path, _run(UPDATE, quoted, UPGRADE, INSTALL, CLEAN))
    assert found == [], f"{quoted!r} was refused: {found}"


@pytest.mark.parametrize(
    "upgrade",
    ["A='x|y' apt-get upgrade -y", 'A="x;y" apt-get upgrade -y', "A='x&y' apt-get upgrade -y"],
)
def test_quoted_control_text_in_a_prefix_value_passes(tmp_path, upgrade):
    # F1: "a quoted value (`A='x|y'`) may stay accepted".
    found = _upgrade_variant(tmp_path, upgrade)
    assert found == [], f"{upgrade!r} was refused: {found}"


@pytest.mark.parametrize(
    "commands",
    [
        pytest.param((UPDATE + " > /dev/null", UPGRADE, INSTALL, CLEAN), id="update-to-null"),
        pytest.param((UPDATE, UPGRADE + " >/dev/null", INSTALL, CLEAN), id="upgrade-to-null"),
        pytest.param((UPDATE, UPGRADE + " 2>/dev/null", INSTALL, CLEAN), id="upgrade-stderr"),
        pytest.param((UPDATE, UPGRADE + " </dev/null", INSTALL, CLEAN), id="upgrade-stdin"),
        pytest.param((UPDATE, UPGRADE + " >>/tmp/up.log", INSTALL, CLEAN), id="upgrade-append"),
        pytest.param((UPDATE, UPGRADE, INSTALL + " < /dev/null", CLEAN), id="install-stdin"),
        # `2>&1` is a redirection (`>&`), not a single `&` that sends a command to the background.
        pytest.param((UPDATE, UPGRADE + " > /tmp/up.log 2>&1", INSTALL, CLEAN), id="dup-stderr"),
    ],
)
def test_redirection_passes(tmp_path, commands):
    found = _problems_with_run(tmp_path, _run(*commands))
    assert found == [], f"{commands!r} was refused: {found}"


def test_control_text_in_the_comment_after_the_last_command_passes(tmp_path):
    # After the comment cut: the shell runs every command before `#`.
    apt_run = _run(UPDATE, UPGRADE, INSTALL, CLEAN + " # done; (a | b) || c & `d` $(e)")
    assert _problems_with_run(tmp_path, apt_run) == []


def test_control_text_in_a_dockerfile_comment_line_passes(tmp_path):
    # Docker drops a whole-line comment between continuation lines before the shell sees it.
    apt_run = (
        f"RUN {UPDATE} \\\n"
        "# a | b; (c) || d & `e` $(f)\n"
        f"    && {UPGRADE} \\\n"
        f"    && {INSTALL} \\\n"
        f"    && {CLEAN}\n"
    )
    assert _problems_with_run(tmp_path, apt_run) == []


def test_control_text_in_another_runtime_run_passes(tmp_path):
    # G-18 reads the apt RUN only; another RUN of the runtime stage is not judged by it.
    found = _problems_with_run(tmp_path, APT_RUN + "RUN echo ready | tee /tmp/ready; true\n")
    assert found == [], found


# --- ordinary layouts the reviewer saw pass (green today) -----------------------------------


@pytest.mark.parametrize(
    "apt_run",
    [
        pytest.param(
            f"RUN {UPDATE} &&\\\n{UPGRADE} &&\\\n{INSTALL} &&\\\n{CLEAN}\n",
            id="and-backslash-unindented",
        ),
        pytest.param(
            f"RUN {UPDATE}\\\n&& {UPGRADE}\\\n&& {INSTALL}\\\n&& {CLEAN}\n",
            id="backslash-then-unindented-and",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n    && apt-get upgrade\\\n    -y \\\n    && {INSTALL} \\\n"
            f"    && {CLEAN}\n",
            id="upgrade-backslash-indented-y",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n\t&& {UPGRADE} \\\n\t&& {INSTALL} \\\n\t&& {CLEAN}\n",
            id="tab-indents",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n    # take the updates\n    && {UPGRADE} \\\n    && {INSTALL} \\\n"
            f"    && {CLEAN}\n",
            id="comment-line-inside",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n\n    && {UPGRADE} \\\n    && {INSTALL} \\\n    && {CLEAN}\n",
            id="blank-line-inside",
        ),
        pytest.param(f"  {APT_RUN}", id="indented-run"),
        pytest.param(f"RUN {UPDATE} && {UPGRADE} && {INSTALL} && {CLEAN}\n", id="single-line"),
        pytest.param(
            f"RUN {UPDATE} \\  \n    && {UPGRADE} \\\t\n    && {INSTALL} \\\n    && {CLEAN}\n",
            id="blanks-after-backslash",
        ),
        pytest.param(
            f"RUN {UPDATE} &&\\\n    {UPGRADE} &&\\\n    {INSTALL} &&\\\n    {CLEAN}\n",
            id="one-command-per-line",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n    && {UPGRADE} \\\n"
            "    && apt-get install -y --no-install-recommends \\\n"
            "        postgresql-client-17 \\\n"
            f"    && {CLEAN}\n",
            id="package-on-its-own-line",
        ),
        pytest.param(
            f"RUN {UPDATE} \\\n    && apt-get up\\\ngrade -y \\\n    && {INSTALL} \\\n"
            f"    && {CLEAN}\n",
            id="upgrade-split-in-the-word",
        ),
        pytest.param(
            _run("export DEBIAN_FRONTEND=noninteractive", UPDATE, UPGRADE, INSTALL, CLEAN),
            id="export-first",
        ),
        pytest.param(_run(UPDATE, UPGRADE, "echo http://x/y#frag", INSTALL, CLEAN), id="url-hash"),
        pytest.param(_run(UPDATE, "echo \\# x", UPGRADE, INSTALL, CLEAN), id="escaped-hash"),
        pytest.param(_run(UPDATE, "echo 'a'#b", UPGRADE, INSTALL, CLEAN), id="hash-in-word"),
        pytest.param(_run(UPDATE, "echo {#x", UPGRADE, INSTALL, CLEAN), id="brace-hash"),
        pytest.param(_run(UPDATE, "echo $#", UPGRADE, INSTALL, CLEAN), id="dollar-hash"),
        pytest.param(_run(UPDATE, "echo ${#A}", UPGRADE, INSTALL, CLEAN), id="dollar-brace-hash"),
    ],
)
def test_ordinary_layout_passes(tmp_path, apt_run):
    found = _problems_with_run(tmp_path, apt_run)
    assert found == [], f"an ordinary layout was refused: {found}"


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get upgrade -y --with-new-pkgs",
        "apt-get upgrade -y --no-install-recommends",
        "apt-get upgrade -y --allow-downgrades",
        "apt-get upgrade -y --auto-remove",
        "apt-get upgrade -y -q",
        "apt-get upgrade -y --quiet",
        "apt-get upgrade -y -o Dpkg::Options::=--force-confold",
        "apt-get upgrade -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold",
        "apt-get dist-upgrade -y",
        "apt-get -y upgrade",
        "DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
        "env DEBIAN_FRONTEND=noninteractive apt-get upgrade -y",
        "A=1 B=2 C=3 apt-get upgrade -y",
        # G-18 keeps redirections: the shell runs this upgrade (F1 listed it as running).
        "A=1>/dev/null apt-get upgrade -y",
    ],
)
def test_ordinary_upgrade_passes(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert found == [], f"{upgrade!r} was refused: {found}"


# --- G-19, F2: the empty sense word on a refused flag (red) ---------------------------------


@pytest.mark.parametrize(
    "flag",
    [
        "---simulate",
        "---s",
        "---recon",
        "---d",
        "---dry-run",
        "---no-act",
        "---just-print",
        "---download-only",
        "---print-uris",
        "---assume-no",
        "---trivial-only",
        "---simulate=true",
        "---SIMULATE",
    ],
)
def test_empty_sense_word_on_a_refused_flag_fails(tmp_path, flag):
    found = _upgrade_variant(tmp_path, f"apt-get upgrade -y {flag}")
    assert _upgrade_problems(found), f"{flag!r} passed: {found}"


# --- G-20, F3: every option that turns off downloading, and --fix-missing / -m (red) ---------
# Controls (green today, MKC-497): `--no-download` and `-o APT::Get::Download=false`.


@pytest.mark.parametrize(
    "flag",
    [
        # F3's spellings (with apt: alone each stops the build; with -m the run is silent).
        "--without-download",
        "--disable-download",
        "--false-download",
        "--off-download",
        "--0-download",
        "--download=no",
        "--download=false",
        # Any sense word on `download` (fail closed), and `--download=<anything>`.
        "--with-download",
        "--enable-download",
        "--true-download",
        "--on-download",
        "--1-download",
        "--yes-download",
        "--no-download",
        "--Without-Download",
        "--DOWNLOAD=no",
        "--download=yes",
        "--download=0",
        "--download=",
        # F3's silent pairs.
        "--without-download --fix-missing",
        "--download=no -m",
        # --fix-missing / -m on the upgrade line, alone.
        "--fix-missing",
        "-m",
        "--FIX-MISSING",
        "--fix-missing=true",
    ],
)
def test_option_that_turns_off_downloading_fails(tmp_path, flag):
    found = _upgrade_variant(tmp_path, f"apt-get upgrade -y {flag}")
    assert _upgrade_problems(found), f"{flag!r} passed: {found}"


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get -m upgrade -y",
        "apt-get --fix-missing upgrade -y",
        "DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --fix-missing",
    ],
)
def test_fix_missing_anywhere_on_the_upgrade_line_fails(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert _upgrade_problems(found), f"{upgrade!r} passed: {found}"


@pytest.mark.parametrize(
    "flag",
    [
        # apt's other names for `-m` (`--ignore-missing`) and a sense word on it (fail closed).
        "--ignore-missing",
        "--yes-m",
        "--with-fix-missing",
        # The same settings in `-o` form.
        "-o APT::Get::Fix-Missing=true",
        "-o APT::Get::Download=false",
    ],
)
def test_other_spellings_of_fix_missing_or_no_download_fail(tmp_path, flag):
    found = _upgrade_variant(tmp_path, f"apt-get upgrade -y {flag}")
    assert _upgrade_problems(found), f"{flag!r} passed: {found}"


# --- G-21, note 2: APT_CONFIG is read after shell quote removal (red) -----------------------


@pytest.mark.parametrize(
    "before",
    [
        "RUN export APT_'CONFIG'=/tmp/sim.conf\n",
        'RUN export APT_"CONFIG"=/tmp/sim.conf\n',
        "RUN export APT_\\CONFIG=/tmp/sim.conf\n",
        "RUN export 'APT_'CONFIG=/tmp/sim.conf\n",
        "RUN export APT_''CONFIG=/tmp/sim.conf\n",
        'ENV APT_"CONFIG"=/tmp/sim.conf\n',
        "ENV APT_'CONFIG'=/tmp/sim.conf\n",
        'ENV LANG=C.UTF-8 APT_"CONFIG"=/tmp/sim.conf\n',
    ],
)
def test_quoted_apt_config_line_before_the_apt_run_fails(tmp_path, before):
    found = _problems_with_run(tmp_path, before + APT_RUN)
    assert _apt_config_problems(found), found


def test_quoted_apt_config_inside_the_apt_run_fails(tmp_path):
    apt_run = APT_RUN.replace(
        "RUN apt-get update", "RUN export APT_'CONFIG'=/tmp/sim.conf && apt-get update"
    )
    found = _problems_with_run(tmp_path, apt_run)
    assert _apt_config_problems(found), found


@pytest.mark.parametrize(
    "before",
    [
        "ENV MY_APT_CONFIG_DIR=/x\n",
        "ENV APT_CONFIG_DIR=/x\n",
        "ENV DEBIAN_FRONTEND=noninteractive\n",
    ],
)
def test_other_names_still_pass(tmp_path, before):
    assert _problems_with_run(tmp_path, before + APT_RUN) == []
