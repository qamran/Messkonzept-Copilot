"""MKC-310 mutation pass: rules of `vercel_cli_problems` that no message-specific test reached.

Each case builds a frontend job around one `Vercel CLI` step and expects the rule's own
message (a case that only checks "something is reported" is also satisfied by a neighbouring
rule, so a dropped rule survives).
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_workflows

GOOD = """\
for attempt in 1 2; do
  if timeout -k 10s {t} npm install --global --ignore-scripts vercel@65.14.0; then
    exit 0
  fi
  echo "::warning::attempt $attempt failed"
done
echo "::error::failed after 2 attempts"
exit 1
"""


def _job(run: str, step_limit: str = "12", job_limit: str | None = "20") -> str:
    body = "".join(f"          {line}\n" for line in run.splitlines())
    head = f"    timeout-minutes: {job_limit}\n" if job_limit else ""
    return (
        f"  frontend:\n{head}    steps:\n      - name: Vercel CLI (pinned)\n"
        f"        timeout-minutes: {step_limit}\n        run: |\n{body}"
    )


def _problems(job: str) -> str:
    return "\n".join(check_workflows.vercel_cli_problems(job))


def test_the_control_job_is_accepted() -> None:
    assert check_workflows.vercel_cli_problems(_job(GOOD.format(t="5m"))) == []


@pytest.mark.parametrize("t", ["1m", "60", "60s", "10m", "600", "600s"])
def test_the_inner_timeout_limits_are_inclusive(t: str) -> None:
    assert check_workflows.vercel_cli_problems(_job(GOOD.format(t=t), "25", "30")) == []


@pytest.mark.parametrize("t", ["59s", "59", "601s", "601", "30m"])
def test_an_inner_timeout_outside_1_to_10_minutes_is_named(t: str) -> None:
    assert "1 to 10 minutes" in _problems(_job(GOOD.format(t=t), "90", "100"))


def test_a_bare_number_is_seconds() -> None:
    # `timeout 300` is 5 minutes: 12 minutes is above 2 x 300 s, so nothing is reported.
    assert check_workflows.vercel_cli_problems(_job(GOOD.format(t="300"))) == []
    assert "above both attempts" in _problems(_job(GOOD.format(t="400"), "13"))


def test_attempts_with_different_limits_are_named() -> None:
    run = GOOD.format(t="5m") + "timeout 2m npm install --global --ignore-scripts vercel@65.14.0\n"
    assert "one inner 'timeout <n> npm install'" in _problems(_job(run))


def test_three_attempts_are_named_as_such() -> None:
    run = GOOD.format(t="1m").replace("in 1 2;", "in 1 2 3;")
    assert "needs 2 attempts, not 3" in _problems(_job(run))


def test_an_exit_1_only_inside_the_loop_is_not_enough() -> None:
    run = (
        GOOD.format(t="5m")
        .replace("    exit 0\n", "    exit 1\n")
        .replace('echo "::error::failed after 2 attempts"\nexit 1\n', "true\n")
    )
    assert "must 'exit 1' after the last attempt" in _problems(_job(run))


def test_or_true_is_named_on_its_own() -> None:
    run = GOOD.format(t="5m").replace("vercel@65.14.0;", "vercel@65.14.0 || true;")
    assert "must not ignore a failed install" in _problems(_job(run))


def test_a_job_without_timeout_minutes_is_named() -> None:
    assert "below the job's" in _problems(_job(GOOD.format(t="5m"), job_limit=None))
