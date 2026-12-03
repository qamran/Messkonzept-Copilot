"""MKC-360 mutation pass: tests for the gaps that hand mutants of the `gitleaks` job found.

`test_gitleaks_range.py` pins the scan range, the two self-tests and a few checker rules.
Hand mutants showed three more kinds of gap, closed here:

1. The job's shell: a scan that swallows its exit code, a self-test whose failure branch
   does not `exit 1`, an exit code that is not captured, a control that checks the wrong
   variable, a key that is never committed, a checkout that stays on the side branch, a
   dropped checksum check.
2. Each rule of `gitleaks_problems` in `scripts/check_workflows.py`: one mutation of the
   job per rule, and the rule's own message must appear.
3. Two things the checker must accept: `--log-opts=HEAD` (quoted or not) and a comment that
   names a forbidden word.
"""

import re
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

KEY_PARTS = '"ghp_" "$suffix"'
SCAN = "      - name: Scan the repository history\n"


def _job(text: str) -> str:
    return check_workflows.job_text(text, "gitleaks")


def _steps(job: str) -> list[str]:
    parts = re.split(r"^(?=      - )", job, flags=re.MULTILINE)
    return [p for p in parts if p.startswith("      - ")]


def _code(step: str) -> str:
    return check_workflows._strip_comments(step)


def _step_named(job: str, start: str) -> str:
    found = [s for s in _steps(job) if s.startswith(f"      - name: {start}")]
    assert len(found) == 1, (start, [s.splitlines()[0] for s in _steps(job)])
    return found[0]


def _install(job: str) -> str:
    return _step_named(job, "Install gitleaks")


def _first(job: str) -> str:
    return _step_named(job, "Self-test, a fake key")


def _ranged(job: str) -> str:
    return _step_named(job, "Self-test, the scan range")


def _scan(job: str) -> str:
    return _step_named(job, "Scan the repository history")


@pytest.fixture
def job() -> str:
    return _job(CI.read_text(encoding="utf-8"))


# ---- 1. the job's shell ----


def test_the_scan_step_does_not_swallow_its_exit_code(job: str) -> None:
    """`gitleaks ... || true` (or continue-on-error) would turn a leak into a green check."""
    for step in (_scan(job), _ranged(job), _first(job)):
        code = _code(step)
        assert "|| true" not in code and "||true" not in code, code
        assert "continue-on-error" not in code, code
    assert "continue-on-error" not in _code(job)
    assert "set +e" not in _code(_scan(job))


def _error_blocks(code: str) -> list[str]:
    """Each `if [ ... ]; then ... fi` block."""
    return re.findall(r"if \[ [^\n]*\]; then\n(.*?)\n\s*fi\b", code, flags=re.DOTALL)


@pytest.mark.parametrize("which", [_first, _ranged])
def test_every_failure_branch_of_a_self_test_exits_1(job: str, which: Callable[[str], str]) -> None:
    code = _code(which(job))
    blocks = _error_blocks(code)
    assert blocks, "the self-test has no `if [ ... ]; then ... fi` check"
    for block in blocks:
        assert re.search(r"^\s*exit 1\s*$", block, re.MULTILINE), block
        assert "::error::" in block, block


def test_the_range_self_test_checks_both_exit_codes(job: str) -> None:
    """Two checks, one per scan; the ranged scan must be 0 and the control 1."""
    code = _code(_ranged(job))
    assert len(_error_blocks(code)) == 2, code


def test_each_exit_code_is_captured_right_after_its_scan(job: str) -> None:
    """`var=$?` follows each scan; `-ne 0` checks a ranged scan's var, `-ne 1` an unranged one."""
    lines = [ln.strip() for ln in _code(_ranged(job)).splitlines() if ln.strip()]
    ranged_vars: set[str] = set()
    control_vars: set[str] = set()
    for i, line in enumerate(lines):
        if not line.startswith("/tmp/gitleaks git"):
            continue
        match = re.fullmatch(r"(\w+)=\$\?", lines[i + 1]) if i + 1 < len(lines) else None
        assert match, f"no `var=$?` right after: {line}"
        has_range = bool(check_workflows.GITLEAKS_RANGE.search(line))
        (ranged_vars if has_range else control_vars).add(match.group(1))
    assert len(ranged_vars) == 1 and len(control_vars) == 1, (ranged_vars, control_vars)
    assert re.search(rf'\[ "\${ranged_vars.copy().pop()}" -ne 0 \]', _code(_ranged(job)))
    assert re.search(rf'\[ "\${control_vars.copy().pop()}" -ne 1 \]', _code(_ranged(job)))


def test_the_first_self_test_captures_the_exit_code_of_its_scan(job: str) -> None:
    code = _code(_first(job))
    assert re.search(r"gitleaks dir /tmp/leaktest [^\n]*\n\s*code=\$\?", code), code


def test_the_range_self_test_commits_the_key_on_the_side_branch_and_returns(job: str) -> None:
    """Order: create the side branch, write and commit the key, go back, then scan."""
    lines = [ln.strip() for ln in _code(_ranged(job)).splitlines() if ln.strip()]
    side = next(i for i, ln in enumerate(lines) if re.search(r"checkout -b|switch -c", ln))
    key = next(i for i, ln in enumerate(lines) if KEY_PARTS in ln and i > side)
    add = next(i for i, ln in enumerate(lines) if re.search(r"\bgit .*\badd\b", ln) and i > key)
    commit = next(
        i for i, ln in enumerate(lines) if re.search(r"\bgit .*\bcommit\b", ln) and i > add
    )
    back = next(
        i
        for i, ln in enumerate(lines)
        if re.search(r"(checkout|switch)( -q)? main\b", ln) and i > commit
    )
    scan = next(i for i, ln in enumerate(lines) if ln.startswith("/tmp/gitleaks git"))
    assert back < scan, lines
    # the committed file is the one the key was written to
    written = re.search(r"> (\S+)$", lines[key])
    assert written and Path(written.group(1)).name in lines[add], (lines[key], lines[add])


def test_the_install_step_checks_the_checksum(job: str) -> None:
    code = _code(_install(job))
    assert "sha256sum -c -" in code and "GITLEAKS_SHA256" in code, code


# ---- 2. each rule of gitleaks_problems ----


def _problems(tmp_path: Path, mutate: Callable[[str], str]) -> list[str]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    ci = tmp_path / ".github" / "workflows" / "ci.yml"
    text = ci.read_text(encoding="utf-8")
    old = _job(text)
    new = mutate(old)
    assert new != old, "the mutation changed nothing"
    ci.write_text(text.replace(old, new, 1), encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "gitleaks" in p.lower()]


def _sub(step: Callable[[str], str], old: str, new: str) -> Callable[[str], str]:
    """Replace `old` by `new` inside one step of the job."""

    def mutate(job: str) -> str:
        target = step(job)
        assert old in target, (old, target)
        return job.replace(target, target.replace(old, new), 1)

    return mutate


def _move_after_scan(step: Callable[[str], str]) -> Callable[[str], str]:
    def mutate(job: str) -> str:
        target = step(job)
        return job.replace(target, "", 1).rstrip("\n") + "\n" + target

    return mutate


def _twice(step: Callable[[str], str]) -> Callable[[str], str]:
    def mutate(job: str) -> str:
        target = step(job)
        return job.replace(target, target + target, 1)

    return mutate


def _whole(old: str, new: str) -> Callable[[str], str]:
    def mutate(job: str) -> str:
        assert old in job, old
        return job.replace(old, new, 1)

    return mutate


RULES = {
    "event in the job": (
        _whole("    env:\n", "    env:\n      X_EVENT: ${{ github.event_name }}\n"),
        "must not depend on the event",
    ),
    "job if": (
        _whole("    timeout-minutes: 10\n", "    timeout-minutes: 10\n    if: always()\n"),
        "no 'if:'",
    ),
    "no fetch-depth": (
        lambda j: re.sub(r"\n\s*fetch-depth: 0[^\n]*", "", j),
        "fetch-depth",
    ),
    "two scan steps": (_twice(_scan), "exactly one gitleaks scan"),
    "scan with --all added": (
        _sub(_scan, "--log-opts HEAD", "--log-opts HEAD --all"),
        "only the checked-out HEAD",
    ),
    "scan with HEAD~1": (
        _sub(_scan, "--log-opts HEAD", "--log-opts HEAD~1"),
        "only the checked-out HEAD",
    ),
    "scan with a second range": (
        _sub(_scan, "--log-opts HEAD", "--log-opts HEAD --log-opts origin/main..HEAD"),
        "only the checked-out HEAD",
    ),
    "scan step if": (
        _sub(_scan, SCAN, SCAN + "        if: github.event_name == 'push'\n"),
        "no 'if:'",
    ),
    "first self-test twice": (_twice(_first), "catches a fake key"),
    "first self-test without the runtime key": (
        _sub(_first, KEY_PARTS, '"ghp_" "x"'),
        "catches a fake key",
    ),
    "first self-test expects another code": (
        _sub(_first, '"$code" -ne 1', '"$code" -ne 2'),
        "catches a fake key",
    ),
    "first self-test scans another path": (
        _sub(_first, "gitleaks dir /tmp/leaktest", "gitleaks dir leaktest"),
        "catches a fake key",
    ),
    "first self-test renamed": (
        _sub(_first, "Self-test, a fake key must be caught", "Fake key check"),
        "catches a fake key",
    ),
    "range self-test twice": (_twice(_ranged), "range self-test"),
    "range self-test renamed": (
        _sub(_ranged, "Self-test, the scan range", "The scan range"),
        "range self-test",
    ),
    "range self-test after the scan": (_move_after_scan(_ranged), "must run before the scan"),
    "first self-test after the scan": (_move_after_scan(_first), "must run before the scan"),
    "range self-test touches the workspace": (
        _sub(_ranged, "rm -rf /tmp/rangetest", "rm -rf /tmp/rangetest $GITHUB_WORKSPACE/x"),
        "throwaway repo under /tmp/",
    ),
    "range self-test without a side branch": (
        _sub(_ranged, "checkout -b side", "checkout -B side"),
        "side branch",
    ),
    "range self-test with a fixed key": (
        _sub(_ranged, KEY_PARTS, '"ghp_" "x"'),
        "key built at runtime",
    ),
    "range self-test without a commit": (
        _sub(_ranged, "git -C /tmp/rangetest commit", "git -C /tmp/rangetest tag"),
        "key built at runtime",
    ),
    "range self-test expects another code": (
        _sub(_ranged, '"$ranged" -ne 0', '"$ranged" -ne 5'),
        "exact range",
    ),
    "range self-test control expects another code": (
        _sub(_ranged, '"$control" -ne 1', '"$control" -ne 5'),
        "positive control",
    ),
    "range self-test control with the range": (
        _sub(
            _ranged,
            "--no-banner\n          control=$?",
            "--no-banner --log-opts HEAD\n          control=$?",
        ),
        "positive control",
    ),
}


@pytest.mark.parametrize("name", sorted(RULES))
def test_check_workflows_reports_each_broken_gitleaks_rule(tmp_path: Path, name: str) -> None:
    mutate, message = RULES[name]
    found = _problems(tmp_path, mutate)
    assert any(message in p for p in found), (message, found)


# ---- 3. what the checker must accept ----


@pytest.mark.parametrize("variant", ["--log-opts=HEAD", '--log-opts "HEAD"', "--log-opts='HEAD'"])
def test_check_workflows_accepts_the_other_spellings_of_the_range(
    tmp_path: Path, variant: str
) -> None:
    def mutate(job: str) -> str:
        return job.replace("--log-opts HEAD", variant)

    assert _problems(tmp_path, mutate) == []


def test_check_workflows_ignores_a_comment_that_names_a_forbidden_word(tmp_path: Path) -> None:
    def mutate(job: str) -> str:
        return job.replace(
            SCAN,
            "      # not github.base_ref, not --all, not continue-on-error\n" + SCAN,
            1,
        )

    assert _problems(tmp_path, mutate) == []
