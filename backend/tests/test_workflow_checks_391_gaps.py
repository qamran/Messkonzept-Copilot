"""MKC-391, test agent: gap tests from the mutation pass on `check_workflows.py`.

The acceptance and development tests use one `git init` line and one install line in a loop,
so a rule that must hold for every line was only proven for one. Each test here names the
rule's own words and has a control that gives no problem.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_workflows

INIT = "git init -q -b main /tmp/rangetest"
RANGED = f"""\
{INIT}
git -C /tmp/rangetest checkout -b side
printf '%s%s' "ghp_" "$suffix" > /tmp/rangetest/leak.env
git -C /tmp/rangetest commit -q -m side
/tmp/gitleaks git /tmp/rangetest --log-opts HEAD
[ "$ranged" -ne 0 ]
/tmp/gitleaks git /tmp/rangetest
[ "$control" -ne 1 ]
"""
INSTALL = "npm install --global --ignore-scripts vercel@65.14.0"
FIRST = f"if timeout -k 10s 5m {INSTALL}; then"
SECOND = f"if timeout -k 10s 5m {INSTALL} ; then"
TWO = f"""\
{FIRST}
  exit 0
fi
{SECOND}
  exit 0
fi
exit 1
"""


def _range(code: str) -> list[str]:
    return check_workflows._range_self_test_problems(code, "--log-opts HEAD")


def _vercel(run: str) -> list[str]:
    body = "".join(f"          {line}\n" for line in run.splitlines())
    job = (
        "    timeout-minutes: 20\n    steps:\n      - name: Vercel CLI (pinned)\n"
        f"        timeout-minutes: 12\n        run: |\n{body}"
    )
    return check_workflows.vercel_cli_problems(job)


def _second(new: str) -> str:
    assert SECOND in TWO
    return TWO.replace(SECOND, new)


# ---- case 1: every `git init` line, and the whole path ----


def test_the_controls_give_no_problem() -> None:
    assert _range(RANGED) == []
    assert _range(RANGED.replace(INIT, f"{INIT}\ngit init -q /tmp/second")) == []
    assert _vercel(TWO) == []


@pytest.mark.parametrize("extra", ["git init -q .", "git init -q /home/runner/second"])
def test_one_git_init_outside_tmp_among_two_is_named(extra: str) -> None:
    for code in (
        RANGED.replace(INIT, f"{INIT}\n{extra}"),
        RANGED.replace(INIT, f"{extra}\n{INIT}"),
    ):
        assert any("git init" in p for p in _range(code)), code


def test_a_self_test_without_git_init_is_named() -> None:
    code = RANGED.replace(INIT, "mkdir -p /tmp/rangetest")
    assert any("git init" in p for p in _range(code))


@pytest.mark.parametrize(
    "path", ["/tmp/a/../../home/runner/work", "/tmp/rangetest/../../etc", "/tmp/a/b", "/tmp/a$X"]
)
def test_a_git_init_path_that_only_starts_under_tmp_is_named(path: str) -> None:
    code = RANGED.replace(INIT, f"git init -q -b main {path}")
    assert any("git init" in p for p in _range(code))


# ---- case 2: a comment is not a command ----

SCAN_JOB = (
    "jobs:\n  gitleaks:\n    steps:\n      - name: Scan\n        run: |\n"
    "{comment}          /tmp/gitleaks git . --log-opts HEAD\n"
)


@pytest.mark.parametrize(
    "comment",
    [
        "          # never: gitleaks git . --log-opts HEAD --log-opts --all\n",
        "          /tmp/gitleaks git . --log-opts HEAD # one --log-opts, not --log-opts twice\n",
    ],
)
def test_a_repeated_log_opts_in_a_comment_is_not_named(comment: str) -> None:
    found = check_workflows.gitleaks_problems(SCAN_JOB.format(comment=comment))
    assert not any("repeated" in p for p in found), found


# ---- case 3: every install's timeout has its own grace ----


@pytest.mark.parametrize("second", ["timeout 5m", "timeout -k 0 5m", "timeout -k 0s 5m"])
def test_one_install_of_two_without_a_grace_is_named(second: str) -> None:
    found = _vercel(_second(f"if {second} {INSTALL} ; then"))
    assert any("-k" in p for p in found), found


def test_the_longest_grace_counts_towards_the_step_limit() -> None:
    # 300 s + 10 s and 300 s + 60 s: the step's 12 minutes must hold two attempts of 360 s.
    for run in (
        _second(f"if timeout -k 60s 5m {INSTALL} ; then"),
        TWO.replace(FIRST, f"if timeout -k 1m 5m {INSTALL}; then"),
    ):
        assert any("above both attempts" in p for p in _vercel(run)), run
    assert not any("above both attempts" in p for p in _vercel(TWO))


# ---- case 4: every install is its own `if` condition ----


def test_one_bare_install_of_two_is_named() -> None:
    found = _vercel(_second(f"timeout -k 10s 5m {INSTALL}\nif true; then"))
    assert any("condition of an 'if" in p for p in found), found


@pytest.mark.parametrize("tail", ["; true; then", "; echo tried; then"])
def test_an_install_that_is_not_the_last_command_of_the_condition_is_named(tail: str) -> None:
    """`if install; true; then` is always true: the failure is ignored."""
    run = TWO.replace(f"{INSTALL}; then", f"{INSTALL}{tail}")
    assert run != TWO
    found = _vercel(run)
    assert any("condition of an 'if" in p for p in found), found
