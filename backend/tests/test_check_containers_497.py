"""MKC-497: the backend image's upgrade rule and runtime-stage reading have no known false pass.

PR #496's review (comment 7439369183, non-blocking notes 1, 3 and 5) found:

1. `scripts/check_containers.py` passes `apt-get upgrade -y --no-act`, `--recon`,
   `apt-get -o APT::Get::Simulate=true upgrade -y` and `apt-get install -y upgrade` (any word
   `upgrade` counts). Coordinator ruling G1: refuse them; the rule passes only a real
   `apt-get upgrade`/`dist-upgrade`/`full-upgrade` run (the sub-command, not any word).
2. The check does not require `runtime` to be the backend Dockerfile's last stage; a stage after
   it would be the built image (no `target` is set) and escape both the cache filter and the
   rule. Ruling G2: require it.
3. The runbook bullet "When the scan fails on a package with a fix" says only "never lower
   `--fail-on`". Ruling G3: it also says what to do (rebuild for a new base digest; the runtime
   stage's upgrade picks the fix up; a fix not yet in trixie-security waits).

Pinned interface (the functions exist today; no new names):

- `check_containers.backend_problems(root: Path) -> list[str]` on a tmp root that holds
  `backend/Dockerfile` and `backend/.dockerignore`.
- Item 1: every refused upgrade yields a problem line that contains `upgrade` (as in MKC-494);
  a valid form yields no problem at all (`[]`).
- Item 2: a stage after `runtime` yields a problem line that contains both `runtime` and
  `last` (no existing message has `last`); the head Dockerfile yields `[]`.
- Item 3: read straight from `docs/251120261645-runbook.md` (no check script: `check_runbook.py`
  is outside the lane's grants): the bullet keeps `--fail-on` and names `digest` and
  `trixie-security`.

Unlisted spellings (`-oAPT::Get::Simulate=true`, `--option APT::Get::Simulate=true`,
`APT::Get::Simulate=1`) are not pinned here: ruling G1 lets the development agent refuse them
or list them in design row 195's known limits.
"""

import re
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
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
BULLET = "- **When the scan fails on a package with a fix:**"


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


def _problems(tmp_path: Path, text: str) -> list[str]:
    return check_containers.backend_problems(_write(tmp_path, text))


def _upgrade_variant(tmp_path: Path, upgrade: str) -> list[str]:
    return _problems(tmp_path, _head().replace(APT_RUN, _run(UPDATE, upgrade, INSTALL, CLEAN), 1))


def _base_image() -> str:
    match = re.search(r"^FROM\s+(\S+)\s+AS\s+runtime\s*$", _head(), re.M)
    assert match, "the real backend/Dockerfile has no 'FROM <image> AS runtime' line"
    return match.group(1)


# --- item 1: the review's false passes fail ------------------------------------------------


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get upgrade -y --no-act",
        "apt-get --no-act upgrade -y",
        "apt-get upgrade -y --recon",
        "apt-get -y --recon upgrade",
        "apt-get -o APT::Get::Simulate=true upgrade -y",
        "apt-get upgrade -y -o APT::Get::Simulate=true",
    ],
)
def test_simulated_upgrade_fails(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert [p for p in found if "upgrade" in p], f"{upgrade!r} passed: {found}"


@pytest.mark.parametrize(
    "upgrade",
    [
        "apt-get install -y upgrade",
        "apt-get -y install upgrade",
        "apt-get install upgrade -y",
    ],
)
def test_upgrade_as_a_package_name_fails(tmp_path, upgrade):
    found = _upgrade_variant(tmp_path, upgrade)
    assert [p for p in found if "upgrade" in p], f"{upgrade!r} passed: {found}"


# --- item 1: the real upgrade runs still pass -----------------------------------------------


@pytest.mark.parametrize("upgrade", ["apt-get upgrade -y", "apt-get -y upgrade"])
def test_real_upgrade_passes(tmp_path, upgrade):
    assert _upgrade_variant(tmp_path, upgrade) == []


@pytest.mark.parametrize(
    "upgrade",
    ["apt-get dist-upgrade -y", "apt-get -y dist-upgrade", "apt-get full-upgrade -y"],
)
def test_dist_and_full_upgrade_pass(tmp_path, upgrade):
    # Ruling G1: "the rule passes only a real apt-get upgrade/dist-upgrade/full-upgrade run".
    assert _upgrade_variant(tmp_path, upgrade) == []


# --- item 2: `runtime` is the last stage ----------------------------------------------------


def test_head_dockerfile_passes():
    assert check_containers.backend_problems(ROOT) == []


@pytest.mark.parametrize(
    "stage",
    [
        pytest.param("FROM runtime AS later\nUSER 10001:10001\n", id="from-runtime-named"),
        pytest.param("FROM runtime\nUSER 10001:10001\n", id="from-runtime-unnamed"),
        pytest.param("FROM {base} AS later\nUSER 10001:10001\n", id="from-pinned-base"),
    ],
)
def test_a_stage_after_runtime_fails(tmp_path, stage):
    text = _head() + "\n" + stage.format(base=_base_image())
    found = _problems(tmp_path, text)
    assert [p for p in found if "runtime" in p and "last" in p], found


def test_a_commented_stage_after_runtime_passes(tmp_path):
    assert _problems(tmp_path, _head() + "\n# FROM runtime AS later\n") == []


# --- item 3: the runbook bullet says what to do ---------------------------------------------


def _bullet() -> str:
    text = RUNBOOK.read_text(encoding="utf-8")
    start = text.find(BULLET)
    assert start >= 0, f"the runbook has no bullet starting {BULLET!r}"
    rest = text[start + len(BULLET) :]
    end = re.search(r"^(- \*\*|#)", rest, re.M)
    return rest[: end.start()] if end else rest


def test_runbook_bullet_keeps_fail_on():
    assert "--fail-on" in _bullet()


@pytest.mark.parametrize("token", ["digest", "trixie-security"])
def test_runbook_bullet_says_what_to_do(token):
    assert token in _bullet(), f"the runbook bullet must name {token!r}"
