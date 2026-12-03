"""MKC-391, development agent: edges of the four rules the acceptance tests do not reach."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_workflows

RUN = """\
for attempt in 1 2; do
  if timeout -k {k} 5m npm install --global --ignore-scripts vercel@65.14.0; then
    exit 0
  fi
done
exit 1
"""
RANGED = """\
git init -q -b main /tmp/rangetest
git -C /tmp/rangetest checkout -b side
printf '%s%s' "ghp_" "$suffix" > /tmp/rangetest/leak.env
git -C /tmp/rangetest commit -q -m side
/tmp/gitleaks git /tmp/rangetest --log-opts HEAD
[ "$ranged" -ne 0 ]
/tmp/gitleaks git /tmp/rangetest
[ "$control" -ne 1 ]
"""


def _vercel(k: str, step_limit: str = "12") -> str:
    body = "".join(f"          {line}\n" for line in RUN.format(k=k).splitlines())
    job = (
        "    timeout-minutes: 20\n    steps:\n      - name: Vercel CLI (pinned)\n"
        f"        timeout-minutes: {step_limit}\n        run: |\n{body}"
    )
    return "\n".join(check_workflows.vercel_cli_problems(job))


def test_the_kill_grace_counts_towards_the_step_limit() -> None:
    # 2 x (300 s + 10 s) is below 12 minutes; 2 x (300 s + 60 s) fills them.
    assert _vercel("10s") == ""
    assert "above both attempts" in _vercel("60s")
    assert "above both attempts" in _vercel("1m")
    assert "above both attempts" not in _vercel("60s", "13")


def test_a_grace_that_is_not_a_duration_is_no_inner_timeout() -> None:
    assert "one inner 'timeout <n> npm install'" in _vercel("soon")


@pytest.mark.parametrize("k", ["0", "0s", "00m"])
def test_a_zero_grace_is_no_grace(k: str) -> None:
    # GNU timeout reads a duration of 0 as "off": no SIGKILL is ever sent.
    assert "-k" in _vercel(k)


def test_the_control_range_self_test_is_accepted() -> None:
    assert check_workflows._range_self_test_problems(RANGED, "--log-opts HEAD") == []


@pytest.mark.parametrize(
    "init",
    ["git init -q -b main", "git init -q /tmp/", "git init /tmp/a /srv/b", "git init /tmp/../x"],
)
def test_a_git_init_without_a_tmp_path_is_named(init: str) -> None:
    code = RANGED.replace("git init -q -b main /tmp/rangetest", init)
    assert any(
        "git init" in p for p in check_workflows._range_self_test_problems(code, "--log-opts HEAD")
    )


def test_a_repeated_log_opts_on_a_continued_line_is_named(tmp_path: Path) -> None:
    job = (
        "jobs:\n  gitleaks:\n    steps:\n      - name: Scan\n        run: |\n"
        "          /tmp/gitleaks git . --log-opts HEAD \\\n            --log-opts --all\n"
    )
    assert any("repeated" in p for p in check_workflows.gitleaks_problems(job))
    one = job.replace(" \\\n            --log-opts --all", "")
    assert not any("repeated" in p for p in check_workflows.gitleaks_problems(one))


# ---- mutation follow-ups: the `git init` command's own target, a negated install ----


@pytest.mark.parametrize(
    "init",
    [
        "git init -q . && cd /tmp/rangetest",
        "git init -q .; mkdir /tmp/x",
        "git init -q . || mkdir /tmp/x",
        "git init -q . | tee /tmp/log",
        "git init -q && cd /tmp/rangetest",
        "git init -q /srv/repo&&cd /tmp/rangetest",
    ],
)
def test_a_tmp_path_after_the_git_init_command_does_not_count(init: str) -> None:
    code = RANGED.replace("git init -q -b main /tmp/rangetest", init)
    assert any(
        "git init" in p for p in check_workflows._range_self_test_problems(code, "--log-opts HEAD")
    )


@pytest.mark.parametrize(
    "init",
    [
        "git init -q -b main /tmp/rangetest && cd /srv",
        "git init -q -b main /tmp/rangetest; cd .",
        "git init -q -b main /tmp/rangetest || exit 1",
        "git init -q -b main /tmp/rangetest | cat",
        "mkdir -p /tmp && git init -q /tmp/rangetest",
    ],
)
def test_a_tmp_target_before_another_command_is_accepted(init: str) -> None:
    code = RANGED.replace("git init -q -b main /tmp/rangetest", init)
    assert check_workflows._range_self_test_problems(code, "--log-opts HEAD") == []


@pytest.mark.parametrize(
    "condition",
    [
        "if ! timeout",
        "if  !  timeout",
        "if true && ! timeout",
        "if\t! timeout",
    ],
)
def test_a_negated_install_condition_is_named(condition: str) -> None:
    job = RUN.format(k="10s").replace("if timeout", condition)
    body = "".join(f"          {line}\n" for line in job.splitlines())
    found = check_workflows.vercel_cli_problems(
        "    timeout-minutes: 20\n    steps:\n      - name: Vercel CLI (pinned)\n"
        f"        timeout-minutes: 12\n        run: |\n{body}"
    )
    assert any("negated" in p and "if !" in p for p in found), found
