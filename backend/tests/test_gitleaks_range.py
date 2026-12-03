"""MKC-360: CI's `gitleaks` job scans only the history reachable from the checked-out HEAD.

On a PR, `actions/checkout` checks out `refs/pull/<n>/merge`: `main`'s history plus the
PR's commits. With `fetch-depth: 0` the default `--all` also reaches every other branch,
so one branch's flagged line failed another branch's PR. The scan step now passes
`--log-opts HEAD`; on a push to `main`, HEAD is `main`, so it is still the full history.

The job's own steps are pinned here (the binary runs only in CI): the scan range, the
first self-test (a fake key in a directory is caught), and a second self-test (a key on a
side branch passes the range scan, a positive control scanning the side branch fails).
`scripts/check_workflows.py` must report each rule when it is broken.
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

# `--log-opts HEAD`, `--log-opts=HEAD`, quoted or not.
RANGE = re.compile(r"--log-opts(?:=|\s+)[\"']?HEAD[\"']?(?=\s|$)")
LOG_OPTS = re.compile(r"--log-opts(?:=|\s+)\S+")
KEY_PARTS = '"ghp_" "$suffix"'


def _job(text: str) -> str:
    return check_workflows.job_text(text, "gitleaks")


def _steps(job: str) -> list[str]:
    """The job's steps, each from its `- ` line to the next one."""
    parts = re.split(r"^(?=      - )", job, flags=re.MULTILINE)
    return [p for p in parts if p.startswith("      - ")]


def _name(step: str) -> str:
    match = re.search(r"^      - name:\s*(.+)$", step, re.MULTILINE)
    return match.group(1).strip() if match else ""


def _code(step: str) -> str:
    return check_workflows._strip_comments(step)


def _scan_step(job: str) -> str:
    """The step that scans the repository's history (`gitleaks git .`)."""
    found = [s for s in _steps(job) if re.search(r"gitleaks git \.", _code(s))]
    assert len(found) == 1, [_name(s) for s in _steps(job)]
    return found[0]


def _self_tests(job: str) -> list[str]:
    return [s for s in _steps(job) if _name(s).lower().startswith("self-test")]


def _first_self_test(job: str) -> str:
    found = [s for s in _self_tests(job) if "gitleaks dir" in _code(s)]
    assert len(found) == 1, [_name(s) for s in _steps(job)]
    return found[0]


def _range_self_test(job: str) -> str:
    """The second self-test: the one that builds a throwaway git repository."""
    found = [s for s in _self_tests(job) if "git init" in _code(s)]
    assert len(found) == 1, [_name(s) for s in _steps(job)]
    return found[0]


@pytest.fixture
def ci_text() -> str:
    return CI.read_text(encoding="utf-8")


# ---- criterion 1: a PR's scan reaches only the commits reachable from HEAD ----


def test_the_scan_step_limits_the_range_to_head(ci_text: str) -> None:
    code = _code(_scan_step(_job(ci_text)))
    assert RANGE.search(code), code


def test_the_scan_step_does_not_scan_all_refs(ci_text: str) -> None:
    code = _code(_scan_step(_job(ci_text)))
    assert "--log-opts" in code, "the default range is --all"
    assert "--all" not in code, code


def test_the_scan_range_does_not_depend_on_the_event(ci_text: str) -> None:
    """HEAD is the PR merge ref on a PR and `main` on a push: no event-specific range."""
    job = _code(_job(ci_text))
    assert "github.base_ref" not in job
    assert "github.head_ref" not in job
    assert "github.event" not in job
    value = LOG_OPTS.search(_code(_scan_step(_job(ci_text))))
    assert value is not None, "no --log-opts on the scan step"
    assert ".." not in value.group(0)


# ---- criterion 2: main is still scanned in full, the first self-test stays ----


def test_the_scan_step_runs_on_every_event(ci_text: str) -> None:
    """No `if:` on the scan step or the job: the push to main scans too."""
    job = _job(ci_text)
    assert not re.search(r"^    if:", job, re.MULTILINE)
    assert not re.search(r"^        if:|^      - if:", _scan_step(job), re.MULTILINE)


def test_the_checkout_still_fetches_the_full_history(ci_text: str) -> None:
    """HEAD's history is `main`'s whole history only with a full fetch."""
    assert re.search(r"fetch-depth:\s*0\b", _job(ci_text))


def test_the_first_self_test_is_unchanged(ci_text: str) -> None:
    code = _code(_first_self_test(_job(ci_text)))
    assert "gitleaks dir /tmp/leaktest --redact --no-banner" in code
    assert KEY_PARTS in code
    assert '[ "$code" -ne 1 ]' in code
    assert "gitleaks flagged the fake key (exit 1), as expected." in code


def test_the_self_tests_run_before_the_scan(ci_text: str) -> None:
    job = _job(ci_text)
    names = [_name(s) for s in _steps(job)]
    scan = names.index(_name(_scan_step(job)))
    for step in (_first_self_test(job), _range_self_test(job)):
        assert names.index(_name(step)) < scan


# ---- the second self-test: a key on a side branch ----


def test_a_second_self_test_exists(ci_text: str) -> None:
    job = _job(ci_text)
    assert len(_self_tests(job)) == 2, [_name(s) for s in _steps(job)]


def test_the_range_self_test_builds_a_repo_with_the_key_on_a_side_branch(ci_text: str) -> None:
    code = _code(_range_self_test(_job(ci_text)))
    assert re.search(r"git (?:-C \S+ )?(?:checkout -b|switch -c|branch)\b", code), code
    assert KEY_PARTS in code, "the key is built at runtime, in two parts"
    assert re.search(r"git (?:-C \S+ )?commit\b", code), code


def test_the_range_self_test_scans_with_the_scan_steps_range(ci_text: str) -> None:
    """The throwaway repo is scanned with the job's exact range flag and must pass."""
    job = _job(ci_text)
    scan_flag = RANGE.search(_code(_scan_step(job)))
    assert scan_flag is not None, "the scan step has no HEAD range"
    code = _code(_range_self_test(job))
    assert scan_flag.group(0) in code, code
    assert "gitleaks git" in code
    assert re.search(r'"\$\w+" -ne 0|"\$\w+" -eq 0', code), "the range scan must exit 0"


def test_the_range_self_test_has_a_positive_control(ci_text: str) -> None:
    """A scan that reaches the side branch must exit 1, or the pass above proves nothing."""
    code = _code(_range_self_test(_job(ci_text)))
    assert re.search(r'"\$\w+" -ne 1|"\$\w+" -eq 1', code), "no exit 1 check"
    scans = re.findall(r"gitleaks git [^\n]*", code)
    assert len(scans) >= 2, scans
    assert any(not RANGE.search(s) for s in scans), "a scan without the HEAD range is needed"


def test_the_range_self_test_leaves_the_checkout_alone(ci_text: str) -> None:
    """It works in a temp folder, never in the repository that the scan step then scans."""
    code = _code(_range_self_test(_job(ci_text)))
    assert re.search(r"/tmp/\w+", code), code
    assert "GITHUB_WORKSPACE" not in code


def test_no_committed_file_contains_a_key_shape(ci_text: str) -> None:
    assert not re.search(r"ghp_[A-Za-z0-9]{20,}", ci_text)


# ---- check_workflows.py reports each broken rule ----


def _gitleaks_problems(tmp_path: Path, mutate: Callable[[str], str]) -> list[str]:
    """check_workflows' gitleaks problems for a copy of the workflows with the job changed."""
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    ci = tmp_path / ".github" / "workflows" / "ci.yml"
    text = ci.read_text(encoding="utf-8")
    job = _job(text)
    new = mutate(job)
    assert new != job, "the mutation changed nothing: the rule has nothing to guard"
    ci.write_text(text.replace(job, new, 1), encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "gitleaks" in p.lower()]


def test_the_repository_workflows_pass_check_workflows() -> None:
    assert check_workflows.problems(ROOT) == []


def test_check_workflows_reports_a_scan_without_the_range(tmp_path: Path) -> None:
    def mutate(job: str) -> str:
        return re.sub(r"\s*--log-opts(?:=|\s+)\S+", "", job)

    assert _gitleaks_problems(tmp_path, mutate)


def test_check_workflows_reports_a_scan_of_all_refs(tmp_path: Path) -> None:
    def mutate(job: str) -> str:
        return re.sub(r"(--log-opts(?:=|\s+))[\"']?HEAD[\"']?", r"\1--all", job)

    assert _gitleaks_problems(tmp_path, mutate)


def test_check_workflows_reports_a_missing_scan_step(tmp_path: Path) -> None:
    def mutate(job: str) -> str:
        return job.replace(_scan_step(job), "")

    assert _gitleaks_problems(tmp_path, mutate)


def test_check_workflows_reports_a_missing_first_self_test(tmp_path: Path) -> None:
    def mutate(job: str) -> str:
        return job.replace(_first_self_test(job), "")

    assert _gitleaks_problems(tmp_path, mutate)


def test_check_workflows_reports_a_missing_range_self_test(tmp_path: Path) -> None:
    def mutate(job: str) -> str:
        return job.replace(_range_self_test(job), "")

    assert _gitleaks_problems(tmp_path, mutate)


def test_check_workflows_reports_a_range_self_test_without_the_positive_control(
    tmp_path: Path,
) -> None:
    def mutate(job: str) -> str:
        step = _range_self_test(job)
        return job.replace(step, re.sub(r"(?m)^.*gitleaks git(?!.*--log-opts).*$", "", step))

    assert _gitleaks_problems(tmp_path, mutate)


def test_check_workflows_reports_a_range_self_test_with_another_range(tmp_path: Path) -> None:
    def mutate(job: str) -> str:
        step = _range_self_test(job)
        return job.replace(step, re.sub(r"(--log-opts(?:=|\s+))[\"']?HEAD[\"']?", r"\1main", step))

    assert _gitleaks_problems(tmp_path, mutate)
