"""MKC-494 mutation pass: gap tests for the mutants the red tests let survive.

Each test is red on its mutant of `scripts/check_containers.py` (the runtime-stage upgrade
rule) or `scripts/check_workflows.py` (`build_cache_problems`) and green on the head. The
mutants and the accepted survivors are listed in `handoff/lane-g.md`, "Mutation pass
(MKC-494)".

Same interfaces as `test_check_containers_494.py` and `test_workflow_checks_494.py`: a refused
Dockerfile gives a `backend_problems` line with `upgrade`; a refused build step gives a
`problems` line with `no-cache-filters` and the job name in quotes.
"""

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_containers  # noqa: E402
import check_workflows  # noqa: E402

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
    return "RUN " + " \\\n    && ".join(commands) + "\n"


def _dockerfile_problems(tmp_path: Path, text: str) -> list[str]:
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "Dockerfile").write_text(text, encoding="utf-8")
    shutil.copy(ROOT / "backend" / ".dockerignore", backend / ".dockerignore")
    return [p for p in check_containers.backend_problems(tmp_path) if "upgrade" in p]


def _head_dockerfile() -> str:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert APT_RUN in text
    return text


# --- check_containers.py ---------------------------------------------------------------


@pytest.mark.parametrize(
    "commands",
    [
        # mutant C3: the upgrade without `-y` (it would wait for an answer and abort).
        pytest.param((UPDATE, "apt-get upgrade", INSTALL, CLEAN), id="upgrade-without-y"),
        # mutant C9: the lists' removal no longer required.
        pytest.param((UPDATE, UPGRADE, INSTALL), id="no-rm"),
        # mutant C11: `apt-get update` no longer required (any first command counts).
        pytest.param(("apt-get clean", UPGRADE, INSTALL, CLEAN), id="no-update"),
        # mutant C12: the install in the apt RUN need not be postgresql-client-17.
        pytest.param(
            (UPDATE, UPGRADE, "apt-get install -y --no-install-recommends curl", CLEAN),
            id="other-package",
        ),
    ],
)
def test_the_apt_run_needs_every_step(tmp_path, commands):
    apt = _run(*commands)
    if "postgresql-client-17" not in apt:
        # the pg install in a RUN of its own, so only the upgrade rule can refuse it
        apt += _run(UPDATE, INSTALL, CLEAN)
    found = _dockerfile_problems(tmp_path, _head_dockerfile().replace(APT_RUN, apt, 1))
    assert found, commands


def test_the_apt_run_in_a_stage_after_runtime_does_not_count(tmp_path):
    # mutant C2: the runtime stage read to the end of the file, not to the next FROM.
    text = _head_dockerfile().replace(APT_RUN, _run(UPDATE, INSTALL, CLEAN), 1)
    text += "\nFROM runtime AS extra\nUSER 0\n" + APT_RUN + "USER 10001:10001\n"
    assert _dockerfile_problems(tmp_path, text)


# --- check_workflows.py ----------------------------------------------------------------

CACHE_FROM = "          cache-from: type=gha,scope=backend\n"
FILTER = "          no-cache-filters: runtime\n"
NO_CACHE_LINE = re.compile(r"^[ \t]*no-cache-filters:.*\n", re.MULTILINE)


def _build_step(text: str, job: str) -> str:
    steps = check_workflows._steps(check_workflows.job_text(text, job))
    found = [s for s in steps if "docker/build-push-action@" in s and "context: backend" in s]
    assert len(found) == 1, job
    return found[0]


def _with_filters(text: str) -> str:
    text = NO_CACHE_LINE.sub("", text)
    for job in ("image", "publish"):
        step = _build_step(text, job)
        text = text.replace(step, step.replace(CACHE_FROM, CACHE_FROM + FILTER, 1), 1)
    return text


def _workflow_problems(tmp_path: Path, text: str) -> list[str]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(text, encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "no-cache-filters" in p]


def _ci() -> str:
    return (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def test_a_filter_in_another_step_of_the_job_does_not_count(tmp_path):
    # mutant W5: the filter searched in the whole job, not in the build step.
    text = _with_filters(_ci())
    step = _build_step(text, "publish")
    text = text.replace(step, step.replace(FILTER, "", 1), 1)
    login = "          username: ${{ github.actor }}\n"
    # the registry login's `with:` (the only such line in ci.yml) is in `publish`
    assert text.count(login) == 1 and login in check_workflows.job_text(text, "publish")
    text = text.replace(login, login + FILTER, 1)
    assert FILTER in check_workflows.job_text(text, "publish")
    found = _workflow_problems(tmp_path, text)
    assert any("'publish'" in p for p in found), found


def test_a_cached_build_of_another_context_is_not_refused(tmp_path):
    # mutant W1: every build-push step refused, not only the backend's.
    text = _with_filters(_ci())
    step = _build_step(text, "image")
    other = step.replace("context: backend", "context: frontend", 1).replace(FILTER, "", 1)
    text = text.replace(step, step + other, 1)
    assert _workflow_problems(tmp_path, text) == []
