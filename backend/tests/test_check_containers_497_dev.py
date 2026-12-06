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
