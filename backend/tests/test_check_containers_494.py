"""MKC-494 item 2 and 3: `check_containers.py`'s MKC-492 rule cannot pass falsely.

PR #493's review (comments 7437797178 and 7437902923) found that the rule, a bare search for
`apt-get upgrade -y` in the text after `AS runtime`, passes an upgrade in its own `RUN` after
the lists are removed, an `echo` of the text, `--dry-run`, and a Dockerfile with no
`AS runtime` marker; and that it fails the valid `apt-get -y upgrade`.

Coordinator ruling 3: the check reads the runtime stage's `RUN` instructions (backslash
continuations joined) and requires one `RUN` whose `&&`-separated commands include
`apt-get update`, then an upgrade (`apt-get upgrade -y` or `apt-get -y upgrade`, with no
`--dry-run`, `-s`, `--simulate` or `--just-print`), then the `postgresql-client-17` install,
before `rm -rf /var/lib/apt/lists/*`. An `echo` of the text, an upgrade in its own `RUN`, or a
missing `AS runtime` marker fails. The current Dockerfile passes.

Pinned interface (the functions exist today; no new names):

- `check_containers.backend_problems(root: Path) -> list[str]` on a tmp root that holds
  `backend/Dockerfile` and `backend/.dockerignore`.
- Every failure of the rule yields a problem line that contains the token `upgrade`
  (the missing-marker case may instead, or also, name `AS runtime`).
- A valid form yields no problem at all (`backend_problems(tmp) == []`).
- Item 3: the module docstring (`check_containers.__doc__`) names `MKC-492` and `upgrade`.

Already green on the branch's first head (9 of 24): the current Dockerfile (two tests) and
its single-line form (the old rule's `apt-get upgrade -y` is in them); the upgrade placed only
in the builder (the old rule reads only the text after `AS runtime`); no upgrade at all; and
the four simulated forms with the flag before `upgrade` (the old literal `apt-get upgrade -y`
is absent from them). They guard the new rule against over-correcting or regressing.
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
BUILDER_SYNC = "RUN uv sync --locked --no-dev --no-install-project\n"


def _run(*commands: str) -> str:
    """One RUN with its commands joined by `&&` over backslash continuations."""
    return "RUN " + " \\\n    && ".join(commands) + "\n"


def _write(tmp_path: Path, text: str) -> Path:
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "Dockerfile").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "backend" / ".dockerignore", backend / ".dockerignore")
    return tmp_path


def _head() -> str:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert APT_RUN in text, "the real backend/Dockerfile no longer has the MKC-492 apt RUN"
    return text


def _variant(tmp_path: Path, apt: str) -> list[str]:
    return check_containers.backend_problems(_write(tmp_path, _head().replace(APT_RUN, apt, 1)))


def _rule_lines(found: list[str]) -> list[str]:
    return [p for p in found if "upgrade" in p]


# --- the valid forms pass --------------------------------------------------------------


def test_head_dockerfile_passes():
    assert check_containers.backend_problems(ROOT) == []


def test_head_dockerfile_passes_from_a_copy(tmp_path):
    assert check_containers.backend_problems(_write(tmp_path, _head())) == []


def test_short_flag_before_upgrade_passes(tmp_path):
    assert _variant(tmp_path, _run(UPDATE, "apt-get -y upgrade", INSTALL, CLEAN)) == []


def test_single_line_run_passes(tmp_path):
    apt = f"RUN {UPDATE} && {UPGRADE} && {INSTALL} && {CLEAN}\n"
    assert _variant(tmp_path, apt) == []


# --- the review's false passes fail ----------------------------------------------------


def test_upgrade_in_its_own_later_run_fails(tmp_path):
    apt = _run(UPDATE, INSTALL, CLEAN) + f"RUN {UPGRADE}\n"
    assert _rule_lines(_variant(tmp_path, apt)), "an upgrade after the lists are gone passed"


def test_upgrade_in_its_own_earlier_run_fails(tmp_path):
    apt = _run(UPDATE, UPGRADE) + _run(UPDATE, INSTALL, CLEAN)
    assert _rule_lines(_variant(tmp_path, apt)), "update, upgrade and install must share one RUN"


@pytest.mark.parametrize("echo", [f'echo "{UPGRADE}"', f"echo {UPGRADE}", f"echo '{UPGRADE}'"])
def test_echo_of_the_upgrade_fails(tmp_path, echo):
    assert _rule_lines(_variant(tmp_path, _run(UPDATE, echo, INSTALL, CLEAN))), echo


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get upgrade -y --dry-run",
        "apt-get --dry-run upgrade -y",
        "apt-get upgrade -y -s",
        "apt-get -s upgrade -y",
        "apt-get upgrade -y --simulate",
        "apt-get --simulate -y upgrade",
        "apt-get upgrade -y --just-print",
        "apt-get -y --just-print upgrade",
    ],
)
def test_simulated_upgrade_fails(tmp_path, upgrade):
    assert _rule_lines(_variant(tmp_path, _run(UPDATE, upgrade, INSTALL, CLEAN))), upgrade


def test_missing_runtime_marker_fails(tmp_path):
    text = _head()
    assert text.count(" AS runtime") == 1
    found = check_containers.backend_problems(_write(tmp_path, text.replace(" AS runtime", "", 1)))
    assert [p for p in found if "upgrade" in p or "AS runtime" in p], found


def test_upgrade_only_in_the_builder_fails(tmp_path):
    text = _head()
    assert BUILDER_SYNC in text
    text = text.replace(BUILDER_SYNC, _run(UPDATE, UPGRADE, CLEAN) + BUILDER_SYNC, 1)
    text = text.replace(APT_RUN, _run(UPDATE, INSTALL, CLEAN), 1)
    assert _rule_lines(check_containers.backend_problems(_write(tmp_path, text)))


# --- the order inside the one RUN ------------------------------------------------------


@pytest.mark.parametrize(
    "commands",
    [
        pytest.param((UPGRADE, UPDATE, INSTALL, CLEAN), id="upgrade-before-update"),
        pytest.param((UPDATE, INSTALL, UPGRADE, CLEAN), id="upgrade-after-install"),
        pytest.param((UPDATE, INSTALL, CLEAN, UPGRADE), id="upgrade-after-clean"),
        pytest.param((UPDATE, INSTALL, CLEAN), id="no-upgrade"),
    ],
)
def test_wrong_order_or_missing_upgrade_fails(tmp_path, commands):
    assert _rule_lines(_variant(tmp_path, _run(*commands))), commands


# --- item 3: the docstring lists the rule ----------------------------------------------


def test_docstring_lists_the_upgrade_rule():
    doc = check_containers.__doc__ or ""
    assert "MKC-492" in doc and "upgrade" in doc, "the module docstring must list the MKC-492 rule"
