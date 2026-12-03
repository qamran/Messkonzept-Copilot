"""MKC-310: run the `Vercel CLI (pinned)` step's script with bash and a fake `npm`.

The step's `run` script is read from `cd.yml` and run as the runner would (`bash -e`, here
with `pipefail` too), with a fake `npm` first on the PATH: no network, no real install. The
fake counts its calls in a file; per test it fails, or hangs, on chosen calls. The inner
`timeout <n> npm install` is scaled down to `timeout 2s` in the copy that runs, so a hang
costs seconds. bash and GNU `timeout` exist on the CI runner (ubuntu) and in Git Bash; a
missing one fails the test, never skips it.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CD = ROOT / ".github" / "workflows" / "cd.yml"
INSTALL_ARGS = "install --global --ignore-scripts vercel@65.14.0"
INNER = re.compile(r"\btimeout(\s+-k\s+\S+)?\s+\d+[smh]?(?=\s+npm install\b)")

# The fake npm: call number N fails when N is in FAIL_CALLS and hangs when N is in HANG_CALLS
# (`exec`, so `timeout`'s signal reaches the sleep and no orphan holds the output pipe).
FAKE_NPM = """\
#!/usr/bin/env bash
n=$(( $(cat "$NPM_COUNT_FILE" 2>/dev/null || echo 0) + 1 ))
echo "$n" > "$NPM_COUNT_FILE"
echo "npm $*" >> "$NPM_LOG_FILE"
case " $DEAF_CALLS " in *" $n "*) trap '' TERM; exec sleep 60 ;; esac
case " $HANG_CALLS " in *" $n "*) exec sleep 60 ;; esac
case " $FAIL_CALLS " in *" $n "*) echo "fake npm: call $n fails" >&2; exit 1 ;; esac
exit 0
"""


def _bash() -> str:
    bash = shutil.which("bash")
    assert bash, "bash is needed to run the step (CI has it, so does Git Bash)"
    return bash


def _step_run() -> str:
    data = yaml.safe_load(CD.read_text(encoding="utf-8"))
    steps = [s for s in data["jobs"]["frontend"]["steps"] if "Vercel CLI" in s.get("name", "")]
    assert len(steps) == 1, steps
    return str(steps[0]["run"])


def _scaled(script: str) -> tuple[str, int]:
    """The script with every inner `timeout <n> npm install` cut to `timeout 2s`."""
    return INNER.subn(lambda m: "timeout" + (" -k 1s" if m.group(1) else "") + " 2s", script)


class Run:
    def __init__(self, proc: subprocess.CompletedProcess[str], calls: int, log: str) -> None:
        self.code = proc.returncode
        self.output = proc.stdout + proc.stderr
        self.calls = calls
        self.log = log


def _run(tmp_path: Path, script: str, fail: str = "", hang: str = "", deaf: str = "") -> Run:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    npm = bin_dir / "npm"
    npm.write_text(FAKE_NPM, encoding="utf-8", newline="\n")
    npm.chmod(0o755)
    step = tmp_path / "step.sh"
    step.write_text(script, encoding="utf-8", newline="\n")
    count, log = tmp_path / "count", tmp_path / "npm.log"
    env = {
        **os.environ,
        "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
        "NPM_COUNT_FILE": count.as_posix(),
        "NPM_LOG_FILE": log.as_posix(),
        "FAIL_CALLS": fail,
        "HANG_CALLS": hang,
        "DEAF_CALLS": deaf,
    }
    version = subprocess.run(
        [_bash(), "--noprofile", "--norc", "-c", "timeout --version"],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    found = version.stdout + version.stderr
    assert "coreutils" in version.stdout, "GNU timeout is needed: " + found
    proc = subprocess.run(
        [_bash(), "--noprofile", "--norc", "-eo", "pipefail", step.as_posix()],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    calls = int(count.read_text().strip()) if count.exists() else 0
    return Run(proc, calls, log.read_text() if log.exists() else "")


def test_the_step_runs_the_pinned_install_once_when_it_succeeds(tmp_path: Path) -> None:
    run = _run(tmp_path, _scaled(_step_run())[0])
    assert run.code == 0, run.output
    assert run.calls == 1
    assert run.log == f"npm {INSTALL_ARGS}\n"


def test_a_failed_first_attempt_is_retried(tmp_path: Path) -> None:
    run = _run(tmp_path, _scaled(_step_run())[0], fail="1")
    assert run.code == 0, run.output
    assert run.calls == 2, run.output
    assert run.log == f"npm {INSTALL_ARGS}\n" * 2


def test_two_failed_attempts_fail_the_step(tmp_path: Path) -> None:
    run = _run(tmp_path, _scaled(_step_run())[0], fail="1 2 3")
    assert run.code != 0, run.output
    assert run.calls == 2, f"one retry, not more: {run.calls} calls"


def test_a_hanging_attempt_is_cut_and_retried(tmp_path: Path) -> None:
    script, n = _scaled(_step_run())
    installs = len(re.findall(r"npm install\b", script))
    assert n == installs and n > 0, "every install must run under an inner timeout"
    run = _run(tmp_path, script, hang="1")
    assert run.code == 0, run.output
    assert run.calls == 2, run.output


def test_two_hanging_attempts_fail_the_step(tmp_path: Path) -> None:
    script, n = _scaled(_step_run())
    assert n > 0, "every install must run under an inner timeout"
    run = _run(tmp_path, script, hang="1 2")
    assert run.code != 0, run.output
    assert run.calls == 2, run.output


@pytest.mark.parametrize("unit", ["5m", "300", "300s"])
def test_the_scaling_covers_each_timeout_spelling(unit: str) -> None:
    """The control: the copy that runs never keeps the real limit."""
    script, n = _scaled(f"timeout {unit} npm install x\n")
    assert (script, n) == ("timeout 2s npm install x\n", 1)


def test_an_attempt_that_ignores_sigterm_is_killed_and_retried(tmp_path: Path) -> None:
    """MKC-391: `timeout -k`: an npm that ignores SIGTERM must not hold the step to its limit."""
    script, n = _scaled(_step_run())
    assert n > 0 and re.search(r"timeout -k \S+ \S+ npm install", script), (
        "every inner timeout needs `-k <grace>` so a SIGTERM-deaf npm is killed"
    )
    run = _run(tmp_path, script, deaf="1")
    assert run.code == 0, run.output
    assert run.calls == 2, run.output


def test_the_real_step_has_timeout_k_10s_5m() -> None:
    assert "timeout -k 10s 5m npm install" in _step_run()
