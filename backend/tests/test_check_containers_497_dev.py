"""MKC-497, the development agent's own cases (ruling G6): the spellings the red tests left open.

The rule reads `apt-get`'s sub-command (the first word that is not an option or an option's
value) and refuses an upgrade that only simulates or downloads. These cases pin the spellings
the test agent did not pin: `-o` attached or long, other `Simulate` values, other `-o` options
before the sub-command (a real run that must pass), and the download-only forms.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_containers  # noqa: E402


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get -oAPT::Get::Simulate=true upgrade -y",
        "apt-get --option APT::Get::Simulate=true upgrade -y",
        "apt-get --option=APT::Get::Simulate=true upgrade -y",
        "apt-get -o APT::Get::Simulate=1 upgrade -y",
        "apt-get -o apt::get::simulate=yes upgrade -y",
        "apt-get -o APT::Get::Download-Only=true upgrade -y",
        "apt-get upgrade -y -d",
        "apt-get upgrade -y --download-only",
        "apt-get upgrade -y --print-uris",
        "apt-get upgrade -y --assume-no",
        "apt-get upgrade -y --no-download",
        "apt-get upgrade -y --trivial-only",
        "apt-get -o APT::Get::Assume-No=true upgrade -y",
        "apt-get -o APT::Get::Trivial-Only=true upgrade -y",
        "apt-get -o APT::Get::Download=false upgrade -y",
        "apt-get -o APT::Get::Print-URIs=true upgrade -y",
        "apt-get -y -qs upgrade",
        "apt-get upgrade -y -qd",
        "apt-get upgrade -y -sq",
        "apt-get upgrade -y --simulate=true",
        "apt-get upgrade -y --dry-run=yes",
        "apt-get upgrade -y -s=1",
        "apt-get upgrade -y --help",
        "apt-get upgrade -y -h",
        "apt-get upgrade -y --version",
        "apt-get upgrade -y -v",
        "apt-get -y",
    ],
)
def test_a_run_that_upgrades_nothing_is_refused(upgrade):
    assert not check_containers._is_upgrade(upgrade.split()), upgrade


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get -o Dpkg::Options::=--force-confold upgrade -y",
        "apt-get -oDpkg::Use-Pty=0 -y upgrade",
        "apt-get --option=Dpkg::Use-Pty=0 upgrade -y",
        "apt-get -q -y upgrade",
        "apt-get -t trixie-security upgrade -y",
    ],
)
def test_a_real_upgrade_with_other_options_passes(upgrade):
    assert check_containers._is_upgrade(upgrade.split()), upgrade


@pytest.mark.parametrize(
    ("words", "command"),
    [
        ("apt-get -y install upgrade", "install"),
        ("apt-get -o APT::Get::Simulate=true upgrade -y", "upgrade"),
        ("apt-get --option=X=1 dist-upgrade", "dist-upgrade"),
        ("apt-get -y", None),
    ],
)
def test_the_sub_command_is_the_first_word_that_is_not_an_option(words, command):
    assert check_containers._apt_subcommand(words.split()) == command


# --- PR #504 review round 1 (ruling G7) ------------------------------------------------------

APT_RUN = """\
RUN apt-get update \\
    && apt-get upgrade -y \\
    && apt-get install -y --no-install-recommends postgresql-client-17 \\
    && rm -rf /var/lib/apt/lists/*
"""


def _problems_with(tmp_path: Path, upgrade: str | None = None, tail: str = "") -> list[str]:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert APT_RUN in text
    if upgrade is not None:
        text = text.replace("apt-get upgrade -y \\", upgrade + " \\", 1)
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "Dockerfile").write_text(text + tail, encoding="utf-8")
    (backend / ".dockerignore").write_text(
        (ROOT / "backend" / ".dockerignore").read_text(encoding="utf-8"), encoding="utf-8"
    )
    return check_containers.backend_problems(tmp_path)


@pytest.mark.parametrize(
    "upgrade",
    [
        # F1: `-o=<setting>`, apt-get's own synopsis spelling.
        "apt-get -o=APT::Get::Simulate=true upgrade -y",
        "apt-get upgrade -y -o=APT::Get::Simulate=true",
        # F2: the shell strips quotes and backslashes before apt sees the words.
        'apt-get -o "APT::Get::Simulate=true" upgrade -y',
        "apt-get -o 'APT::Get::Simulate=true' upgrade -y",
        "apt-get upgrade -y '-s'",
        'apt-get upgrade -y "--simulate"',
        "apt-get upgrade -y \\-s",
        'apt-get "upgrade" -y "--no-act"',
        # F3: apt matches long options without regard to case.
        "apt-get upgrade -y --SIMULATE",
        "apt-get upgrade -y --Simulate",
        "apt-get upgrade -y --No-Act",
        "apt-get upgrade -y --Download-Only",
        "apt-get --OPTION=APT::Get::Simulate=true upgrade -y",
        "apt-get --OPTION APT::Get::Simulate=true upgrade -y",
        "apt-get --Simulate=true upgrade -y",
    ],
)
def test_review_round_1_spellings_are_refused(tmp_path, upgrade):
    assert not check_containers._is_upgrade(upgrade.split()), upgrade
    found = _problems_with(tmp_path, upgrade)
    assert [p for p in found if "upgrade" in p], f"{upgrade!r} passed: {found}"


@pytest.mark.parametrize(
    "upgrade",
    [
        'apt-get "upgrade" -y',
        "apt-get upgrade '-y'",
        'apt-get -o "Dpkg::Options::=--force-confold" upgrade -y',
        "apt-get -o=Dpkg::Use-Pty=0 upgrade -y",
        "apt-get --OPTION=Dpkg::Use-Pty=0 upgrade -y",
    ],
)
def test_quoted_or_upper_case_real_upgrades_pass(tmp_path, upgrade):
    assert check_containers._is_upgrade(upgrade.split()), upgrade
    assert _problems_with(tmp_path, upgrade) == []


def test_an_unbalanced_quote_is_not_an_upgrade():
    assert not check_containers._is_upgrade(["apt-get", "upgrade", "-y", '"'])


@pytest.mark.parametrize(
    "stage",
    ["  FROM runtime AS later\nUSER 10001:10001\n", "\tFROM runtime\nUSER 10001:10001\n"],
)
def test_an_indented_stage_after_runtime_fails(tmp_path, stage):
    # Note 1: Docker ignores leading whitespace before an instruction.
    found = _problems_with(tmp_path, tail="\n" + stage)
    assert [p for p in found if "runtime" in p and "last" in p], found
