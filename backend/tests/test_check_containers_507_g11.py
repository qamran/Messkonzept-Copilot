"""MKC-507, the coordinator's ruling G-11 (07.12.2026): any `APT_CONFIG` in the runtime stage fails.

`APT_CONFIG` points apt at another config file, which can make the upgrade simulate. Decision 254
refused it only as a prefix on the upgrade; `ENV APT_CONFIG=...`, `ARG APT_CONFIG` and
`export APT_CONFIG=...` before the upgrade were a known limit. G-11 refuses an `ENV` or `ARG`
line, an `export` and an assignment that name `APT_CONFIG` anywhere in the runtime stage. The
builder stage does not run the upgrade, so it is not judged.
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
BUILDER_WORKDIR = "WORKDIR /src\n"


def _problems(tmp_path: Path, text: str) -> list[str]:
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "Dockerfile").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "backend" / ".dockerignore", backend / ".dockerignore")
    return check_containers.backend_problems(tmp_path)


def _head() -> str:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert APT_RUN in text and BUILDER_WORKDIR in text
    return text


def _with_apt_run(tmp_path: Path, apt_run: str) -> list[str]:
    text = _head().replace(APT_RUN, apt_run, 1)
    assert apt_run in text
    return _problems(tmp_path, text)


def _apt_config_problems(found: list[str]) -> list[str]:
    return [p for p in found if "APT_CONFIG" in p]


@pytest.mark.parametrize(
    "before",
    [
        "ENV APT_CONFIG=/tmp/sim.conf\n",
        "ENV APT_CONFIG /tmp/sim.conf\n",
        "ENV LANG=C.UTF-8 APT_CONFIG=/tmp/sim.conf\n",
        "ENV LANG=C.UTF-8 \\\n    APT_CONFIG=/tmp/sim.conf\n",
        "env APT_CONFIG=/tmp/sim.conf\n",
        "ARG APT_CONFIG\n",
        "ARG APT_CONFIG=/tmp/sim.conf\n",
        "RUN export APT_CONFIG=/tmp/sim.conf\n",
        "RUN echo 'APT::Get::Simulate \"true\";' > /tmp/sim.conf\nENV APT_CONFIG=/tmp/sim.conf\n",
    ],
)
def test_apt_config_line_before_the_apt_run_fails(tmp_path, before):
    found = _with_apt_run(tmp_path, before + APT_RUN)
    assert _apt_config_problems(found), found


@pytest.mark.parametrize(
    "apt_run",
    [
        # `export` inside the apt RUN, before the upgrade.
        APT_RUN.replace(
            "RUN apt-get update", "RUN export APT_CONFIG=/tmp/sim.conf && apt-get update"
        ),
        # an assignment as its own command, then `export` by name.
        APT_RUN.replace(
            "RUN apt-get update", "RUN APT_CONFIG=/tmp/sim.conf; export APT_CONFIG; apt-get update"
        ),
        # an assignment on the update (the prefix on the upgrade was refused before, decision 254).
        APT_RUN.replace("RUN apt-get update", "RUN APT_CONFIG=/tmp/sim.conf apt-get update"),
    ],
)
def test_apt_config_inside_the_apt_run_fails(tmp_path, apt_run):
    found = _with_apt_run(tmp_path, apt_run)
    assert _apt_config_problems(found), found


def test_apt_config_in_a_later_runtime_run_fails(tmp_path):
    # Fail closed: anywhere in the runtime stage, also after the apt RUN.
    found = _with_apt_run(tmp_path, APT_RUN + "RUN echo APT_CONFIG=/tmp/x > /dev/null\n")
    assert _apt_config_problems(found), found


def test_apt_config_in_the_builder_stage_passes(tmp_path):
    # The builder does not run the upgrade; only the runtime stage is judged.
    text = _head().replace(BUILDER_WORKDIR, "ENV APT_CONFIG=/tmp/b.conf\n" + BUILDER_WORKDIR, 1)
    assert _problems(tmp_path, text) == []


def test_comment_naming_apt_config_passes(tmp_path):
    # A Dockerfile comment line is dropped before the check (as Docker drops it).
    found = _with_apt_run(tmp_path, "# never set APT_CONFIG here\n" + APT_RUN)
    assert found == []


def test_head_dockerfile_passes():
    assert check_containers.backend_problems(ROOT) == []
