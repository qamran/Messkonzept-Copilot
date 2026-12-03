"""MKC-391: `check_workflows.py` catches the four gaps the wave 10 reviews found.

Each case builds a variant of the real workflow in a tmp copy of `.github/` and expects its
own problem line (a case that only asks for "something" is also satisfied by a neighbouring
rule). The problem wording pinned here is the smallest that tells the cases apart.

1. gitleaks range self-test: the `/tmp/` rule is tied to the `git init` path.
2. gitleaks: a repeated `--log-opts` is refused. gitleaks declares `log-opts` as a plain
   cobra/pflag `String` flag (cmd/git.go: `gitCmd.Flags().String("log-opts", ...)`), and
   pflag's stringValue.Set overwrites, so the LAST occurrence wins and an earlier `HEAD`
   would hide a later `--all`.
3. Vercel CLI step: `timeout -k 10s 5m` (the checker accepts `-k`, and names a missing one).
4. Vercel CLI step: each install is the condition of an `if` (under `bash -e` a bare failed
   install ends the step, so nothing retries).
"""

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CD = ROOT / ".github" / "workflows" / "cd.yml"
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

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


def test_the_repository_workflows_pass() -> None:
    assert check_workflows.problems(ROOT) == []


# ---- case 1: the /tmp rule is tied to the git init path ----

INIT = "git init -q -b main /tmp/rangetest"


@pytest.mark.parametrize("target", [".", "/home/runner/rangetest", "$RUNNER_TEMP/rangetest"])
def test_case1_git_init_outside_tmp_is_named(tmp_path: Path, target: str) -> None:
    """Other lines still name /tmp/rangetest and every scan names /tmp/gitleaks."""
    found = _ci_problems(tmp_path, INIT, f"git init -q -b main {target}")
    assert any("git init" in p for p in found), found


def test_case1_another_throwaway_path_under_tmp_is_not_named(tmp_path: Path) -> None:
    found = _ci_problems(tmp_path, INIT, "git init -q -b main /tmp/other-throwaway")
    assert not any("git init" in p for p in found), found


# ---- case 2: a repeated --log-opts ----

SCAN = "/tmp/gitleaks git . --redact --no-banner --verbose --log-opts HEAD"


@pytest.mark.parametrize(
    "tail",
    [
        "--log-opts HEAD --log-opts --all",
        "--log-opts HEAD --log-opts HEAD",
        "--log-opts=--all --log-opts=HEAD",
        "--log-opts HEAD --verbose --log-opts=HEAD",
    ],
)
def test_case2_a_repeated_log_opts_on_the_scan_is_named(tmp_path: Path, tail: str) -> None:
    found = _ci_problems(tmp_path, "--verbose --log-opts HEAD", f"--verbose {tail}")
    assert any("--log-opts" in p and "repeated" in p for p in found), found


def test_case2_a_repeated_log_opts_in_the_self_test_is_named(tmp_path: Path) -> None:
    old = "/tmp/gitleaks git /tmp/rangetest --redact --no-banner --log-opts HEAD"
    found = _ci_problems(tmp_path, old, old + " --log-opts --all")
    assert any("--log-opts" in p and "repeated" in p for p in found), found


def test_case2_one_log_opts_is_not_named_as_repeated(tmp_path: Path) -> None:
    found = _ci_problems(tmp_path, SCAN, SCAN)
    assert not any("repeated" in p for p in found), found


# ---- case 3: timeout -k ----


def test_case3_a_step_with_timeout_k_is_accepted(tmp_path: Path) -> None:
    assert _vercel_problems(tmp_path, GOOD_VERCEL) == []


@pytest.mark.parametrize("variant", ["timeout 5m npm", "timeout 300 npm", "timeout 300s npm"])
def test_case3_a_timeout_without_k_is_named(tmp_path: Path, variant: str) -> None:
    run = GOOD_VERCEL.replace("timeout -k 10s 5m npm", variant)
    found = _vercel_problems(tmp_path, run)
    assert any("-k" in p for p in found), found


def test_case3_the_real_step_uses_timeout_k_10s_5m() -> None:
    step = _cli_step(CD.read_text(encoding="utf-8"))
    assert "timeout -k 10s 5m npm install" in check_workflows._strip_comments(step)


# ---- case 4: each install is the condition of an `if` ----

BARE = """\
for attempt in 1 2; do
  timeout -k 10s 5m npm install --global --ignore-scripts vercel@65.14.0
  echo "::warning::Vercel CLI install attempt $attempt failed or timed out"
done
echo "::error::Vercel CLI install failed after 2 attempts"
exit 1
"""
OUTSIDE = GOOD_VERCEL.replace("if timeout", "timeout").replace("; then", "\n  if true; then")


@pytest.mark.parametrize("run", [BARE, OUTSIDE], ids=["bare install", "install outside the if"])
def test_case4_an_install_without_its_if_is_named(tmp_path: Path, run: str) -> None:
    found = _vercel_problems(tmp_path, run)
    assert any(re.search(r"\bif\b", p) for p in found), found


def test_case4_the_if_form_is_not_named(tmp_path: Path) -> None:
    found = _vercel_problems(tmp_path, GOOD_VERCEL)
    assert not any(re.search(r"\bif\b", p) for p in found), found
