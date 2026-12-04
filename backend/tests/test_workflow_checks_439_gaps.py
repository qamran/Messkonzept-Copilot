"""MKC-439 item 1: `check_workflows.py` closes the gaps the PR #424 review left as notes.

Each case builds a variant and expects its own problem line, with the token that tells it
apart from the neighbouring rules (a case that asks only for "something" is also satisfied by
another rule):

1. A piped Vercel CLI install (`if timeout ... npm install ... | cat; then`): the step runs
   under `bash -e` without `pipefail`, so the `if` reads the last command of the pipe and a
   failed install counts as a success. Token: `pipe`.
2. The repeated-`--log-opts` rule needs the literal `gitleaks git ` today; `gitleaks  git`
   (two spaces, a tab) or a flag between the binary and `git` hides a repeated flag. Token:
   `repeated` and `--log-opts`.
3. The `git init` rule reads the last word of the command, which is not always its target:
   the binary's own `/tmp/gitleaks`, a redirect target, an option's value after the target, or
   `--separate-git-dir` with no target (the work tree is then the current directory) pass
   today. Token: `git init`.
"""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

FLAG = "--log-opts HEAD"
INIT = "git init -q -b main /tmp/rangetest"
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
GOOD_VERCEL = """\
for attempt in 1 2; do
  if timeout -k 10s 5m npm install --global --ignore-scripts vercel@65.14.0; then
    exit 0
  fi
  echo "::warning::Vercel CLI install attempt $attempt failed or timed out"
done
echo "::error::Vercel CLI install failed after 2 attempts"
exit 1
"""
PINNED = "vercel@65.14.0"


def _copy(tmp_path: Path) -> tuple[Path, Path]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    wf = tmp_path / ".github" / "workflows"
    return wf / "ci.yml", wf / "cd.yml"


def _ci_problems(tmp_path: Path, old: str, new: str) -> list[str]:
    ci, _ = _copy(tmp_path)
    text = ci.read_text(encoding="utf-8")
    assert old in text, f"the real ci.yml no longer has {old!r}"
    ci.write_text(text.replace(old, new, 1), encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "gitleaks" in p.lower()]


def _cli_step(text: str) -> str:
    job = check_workflows.job_text(text, "frontend")
    return next(s for s in check_workflows._steps(job) if "vercel cli" in s.lower().split("\n")[0])


def _vercel_problems(tmp_path: Path, run: str) -> list[str]:
    _, cd = _copy(tmp_path)
    text = cd.read_text(encoding="utf-8")
    body = "".join(f"          {line}\n" for line in run.splitlines())
    new = f"      - name: Vercel CLI (pinned)\n        timeout-minutes: 12\n        run: |\n{body}"
    cd.write_text(text.replace(_cli_step(text), new, 1), encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "vercel cli" in p.lower()]


def _init_problems(init: str) -> list[str]:
    code = RANGED.replace(INIT, init)
    return [p for p in check_workflows._range_self_test_problems(code, FLAG) if "git init" in p]


def test_the_repository_workflows_pass() -> None:
    assert check_workflows.problems(ROOT) == []


# ---- 1: a piped install ----


@pytest.mark.parametrize(
    "tail",
    [f"{PINNED} | cat; then", f"{PINNED} 2>&1 | tee /tmp/npm.log; then", f"{PINNED} |& cat; then"],
    ids=["| cat", "2>&1 | tee", "|& cat"],
)
def test_1_a_piped_install_is_named(tmp_path: Path, tail: str) -> None:
    run = GOOD_VERCEL.replace(f"{PINNED}; then", tail)
    found = _vercel_problems(tmp_path, run)
    assert any("pipe" in p.lower() for p in found), found


def test_1_the_unpiped_install_is_not_named(tmp_path: Path) -> None:
    found = _vercel_problems(tmp_path, GOOD_VERCEL)
    assert not any("pipe" in p.lower() for p in found), found


# ---- 2: a repeated --log-opts behind another spelling of `gitleaks git` ----

SCAN = "/tmp/gitleaks git . --redact --no-banner --verbose --log-opts HEAD"
SELF = "/tmp/gitleaks git /tmp/rangetest --redact --no-banner --log-opts HEAD"


@pytest.mark.parametrize(
    "scan",
    [
        "/tmp/gitleaks  git . --redact --no-banner --verbose --log-opts HEAD --log-opts --all",
        "/tmp/gitleaks\tgit . --redact --no-banner --verbose --log-opts HEAD --log-opts --all",
        "/tmp/gitleaks --no-banner git . --redact --verbose --log-opts HEAD --log-opts --all",
    ],
    ids=["two spaces", "a tab", "a flag before git"],
)
def test_2_a_repeated_log_opts_on_the_scan_is_named(tmp_path: Path, scan: str) -> None:
    found = _ci_problems(tmp_path, SCAN, scan)
    assert any("--log-opts" in p and "repeated" in p for p in found), found


def test_2_a_repeated_log_opts_in_the_self_test_is_named(tmp_path: Path) -> None:
    new = "/tmp/gitleaks  git /tmp/rangetest --redact --no-banner --log-opts HEAD --log-opts --all"
    found = _ci_problems(tmp_path, SELF, new)
    assert any("--log-opts" in p and "repeated" in p for p in found), found


def test_2_one_log_opts_after_a_flag_before_git_is_not_repeated(tmp_path: Path) -> None:
    found = _ci_problems(tmp_path, SCAN, "/tmp/gitleaks --no-banner git . --redact --log-opts HEAD")
    assert not any("repeated" in p for p in found), found


# ---- 3: the `git init` command's real target ----


def test_3_git_init_at_the_gitleaks_binary_is_named(tmp_path: Path) -> None:
    """`/tmp/gitleaks` is the binary the install step unpacked, not a throwaway repo."""
    found = _ci_problems(tmp_path, INIT, "git init -q -b main /tmp/gitleaks")
    assert any("git init" in p for p in found), found


@pytest.mark.parametrize(
    "init",
    [
        "git init -q . > /tmp/log",
        "git init -q . >/tmp/log",
        "git init -q . 2> /tmp/log",
        "git init -q . --template /tmp/t",
        "git init --separate-git-dir /tmp/x",
        "git init -q . --separate-git-dir /tmp/x",
    ],
)
def test_3_a_tmp_word_that_is_not_the_target_is_named(init: str) -> None:
    assert _init_problems(init), init


@pytest.mark.parametrize(
    "init",
    [
        "git init -q -b main /tmp/rangetest",
        "git init -q --template /tmp/t /tmp/rangetest",
        "git init -q -b main /tmp/other-throwaway",
    ],
)
def test_3_a_tmp_target_is_accepted(init: str) -> None:
    assert _init_problems(init) == []
