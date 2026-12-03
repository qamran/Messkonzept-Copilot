"""MKC-310: the frontend deploy job times out and retries the Vercel CLI install.

A step-level `timeout-minutes` alone kills the step and nothing retries, so the retry sits
inside the step: each attempt runs under an inner `timeout` (a few minutes), there is one
retry (two attempts at most), and the step's `timeout-minutes` is above both attempts
together. The pinned version, `--ignore-scripts`, the actions and the deploy steps stay as
they are. `scripts/check_workflows.py` must name the "Vercel CLI" step when a rule is
broken. Nothing here runs npm: the install needs the network.
"""

import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CD = ROOT / ".github" / "workflows" / "cd.yml"
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

VERSION = "65.14.0"
INSTALL = re.compile(r"npm install --global --ignore-scripts vercel@" + re.escape(VERSION) + r"\b")
INNER = re.compile(r"\btimeout\s+(?:-k\s+\S+\s+)?(\d+)\s*([smh]?)\s+npm install\b")
STEP_TIMEOUT = re.compile(r"^        timeout-minutes:\s*(\d+)\s*$", re.MULTILINE)
LOOP = re.compile(r"\bfor\s+\w+\s+in\s+([\d ]+?)\s*;")
UNITS = {"": 1, "s": 1, "m": 60, "h": 3600}

# The actions of cd.yml before MKC-310: no new `uses:`.
USES = {
    "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/setup-node@949feb2413d6458794dcd2491c4babbbce0c15c1",
}
DEPLOY_RUN = (
    'vercel pull --yes --environment=production --token="$VERCEL_TOKEN"\n'
    'vercel build --prod --token="$VERCEL_TOKEN"\n'
    'vercel deploy --prebuilt --prod --token="$VERCEL_TOKEN"\n'
)

# One shape that meets every rule (2 attempts x 5 min = 10 min, step limit 12 min).
GOOD_RUN = """\
for attempt in 1 2; do
  if timeout -k 10s 5m npm install --global --ignore-scripts vercel@65.14.0; then
    exit 0
  fi
  echo "::warning::Vercel CLI install attempt $attempt failed or timed out"
done
echo "::error::Vercel CLI install failed after 2 attempts"
exit 1
"""


def _step_text(run: str, timeout: str = "        timeout-minutes: 12\n") -> str:
    body = "".join(f"          {line}\n" if line else "\n" for line in run.splitlines())
    return f"      - name: Vercel CLI (pinned)\n{timeout}        run: |\n{body}"


def _frontend(text: str) -> str:
    return check_workflows.job_text(text, "frontend")


def _cli_step(job: str) -> str:
    steps = check_workflows._steps(job)
    found = [s for s in steps if "vercel cli" in s.split("\n")[0].lower()]
    assert len(found) == 1, [check_workflows._step_name(s) for s in steps]
    return found[0]


def _code(step: str) -> str:
    return check_workflows._strip_comments(step)


def _attempts(code: str) -> int:
    """Install attempts: a `for x in 1 2;` loop times the installs, else the installs."""
    installs = len(re.findall(r"npm install\b", code))
    loop = LOOP.search(code)
    return installs * len(loop.group(1).split()) if loop else installs


def _inner_seconds(code: str) -> int:
    found = INNER.findall(code)
    assert found, "no inner `timeout <n> npm install`"
    assert len(found) == len(re.findall(r"npm install\b", code)), "an install has no timeout"
    secs = {int(n) * UNITS[u] for n, u in found}
    assert len(secs) == 1, "attempts with different timeouts"
    return secs.pop()


@pytest.fixture
def cd_text() -> str:
    return CD.read_text(encoding="utf-8")


# ---- the real cd.yml ----


def test_the_install_step_keeps_the_pinned_version_and_ignore_scripts(cd_text: str) -> None:
    code = _code(_cli_step(_frontend(cd_text)))
    assert INSTALL.search(code), code
    assert len(re.findall(r"vercel@", code)) == len(re.findall(r"npm install\b", code))


def test_each_install_attempt_runs_under_an_inner_timeout(cd_text: str) -> None:
    secs = _inner_seconds(_code(_cli_step(_frontend(cd_text))))
    assert 60 <= secs <= 600, f"an attempt gets {secs}s; a few minutes (1 to 10) is wanted"


def test_the_install_is_retried_once(cd_text: str) -> None:
    assert _attempts(_code(_cli_step(_frontend(cd_text)))) == 2


def test_the_step_timeout_covers_both_attempts(cd_text: str) -> None:
    step = _cli_step(_frontend(cd_text))
    match = STEP_TIMEOUT.search(step)
    assert match, "the step has no timeout-minutes"
    total = _attempts(_code(step)) * _inner_seconds(_code(step))
    assert int(match.group(1)) * 60 > total, (match.group(1), total)
    job_limit = re.search(r"^    timeout-minutes:\s*(\d+)", _frontend(cd_text), re.MULTILINE)
    assert job_limit and int(match.group(1)) < int(job_limit.group(1)), "leave room for the deploy"


def test_a_failed_second_attempt_fails_the_step(cd_text: str) -> None:
    step = _cli_step(_frontend(cd_text))
    code = _code(step)
    assert "|| true" not in code and "continue-on-error" not in step
    assert re.search(r"\bexit 1\b", code), "the step must exit 1 after the last attempt"


def test_no_new_action_is_used(cd_text: str) -> None:
    used = set(re.findall(r"^\s*-?\s*uses:\s*(\S+)", _code(cd_text), re.MULTILINE))
    assert used == USES, used


def test_the_deploy_steps_are_unchanged(cd_text: str) -> None:
    job = _frontend(cd_text)
    steps = check_workflows._steps(job)
    names = [check_workflows._step_name(s) for s in steps]
    assert names[-2:] == [
        "Build and deploy to Vercel production",
        "The production site answers",
    ], names
    deploy = steps[-2]
    assert DEPLOY_RUN in re.sub(r"(?m)^ {10}", "", deploy)
    assert "VERCEL_TOKEN: ${{ secrets.VERCEL_TOKEN }}" in deploy
    assert "VITE_COMMIT: ${{ github.sha }}" in deploy
    assert re.search(r"^    needs: \[backend\]$", job, re.MULTILINE)
    assert re.search(r"^    environment: production$", job, re.MULTILINE)


def test_the_repository_workflows_pass_check_workflows() -> None:
    assert check_workflows.problems(ROOT) == []


def test_the_cd_deploy_script_tests_still_pass() -> None:
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("no bash")
    run = subprocess.run(
        [bash, str(ROOT / "scripts" / "test_cd_deploy.sh")], capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout[-800:] + run.stderr[-800:]


# ---- check_workflows.py names the step when a rule is broken ----


def _cli_problems(tmp_path: Path, step: str) -> list[str]:
    """check_workflows' problems that name the Vercel CLI step, for a cd.yml with that step."""
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    cd = tmp_path / ".github" / "workflows" / "cd.yml"
    text = cd.read_text(encoding="utf-8")
    old = _cli_step(_frontend(text))
    cd.write_text(text.replace(old, step, 1), encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "vercel cli" in p.lower()]


def test_a_good_step_is_accepted(tmp_path: Path) -> None:
    """The control: the shape the rules ask for passes, so the cases below are real."""
    assert _cli_problems(tmp_path, _step_text(GOOD_RUN)) == []


CASES: dict[str, Callable[[], str]] = {
    "no inner timeout": lambda: _step_text(GOOD_RUN.replace("timeout -k 10s 5m ", "")),
    "inner timeout too long": lambda: _step_text(GOOD_RUN.replace("5m npm", "30m npm")),
    "no retry": lambda: _step_text(GOOD_RUN.replace("in 1 2;", "in 1;")),
    "two retries": lambda: _step_text(GOOD_RUN.replace("in 1 2;", "in 1 2 3;")),
    "no step timeout": lambda: _step_text(GOOD_RUN, timeout=""),
    "step timeout equals both attempts": lambda: _step_text(
        GOOD_RUN, "        timeout-minutes: 10\n"
    ),
    "step timeout below both attempts": lambda: _step_text(
        GOOD_RUN, "        timeout-minutes: 6\n"
    ),
    "step timeout fills the job": lambda: _step_text(GOOD_RUN, "        timeout-minutes: 20\n"),
    "no --ignore-scripts": lambda: _step_text(GOOD_RUN.replace("--ignore-scripts ", "")),
    "unpinned version": lambda: _step_text(GOOD_RUN.replace("vercel@65.14.0", "vercel@latest")),
    "another version": lambda: _step_text(GOOD_RUN.replace("65.14.0", "65.13.0")),
    "failure ignored": lambda: _step_text(GOOD_RUN.replace("exit 1\n", "exit 0\n")),
    "continue-on-error": lambda: _step_text(
        GOOD_RUN, "        timeout-minutes: 12\n        continue-on-error: true\n"
    ),
    "step removed": lambda: "",
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_check_workflows_names_the_vercel_cli_step(tmp_path: Path, case: str) -> None:
    found = _cli_problems(tmp_path, CASES[case]())
    assert found, f"{case}: check_workflows.py reports nothing about the Vercel CLI step"
