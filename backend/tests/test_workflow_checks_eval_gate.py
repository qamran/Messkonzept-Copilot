"""MKC-35 (CI eval gate), red tests: the `eval-gate` job in `ci.yml` and its checks
(rulings H1, H3, H5).

The job always runs (no `paths:` filter, no job-level `if:`, no `continue-on-error`), so it
can be a required check; it reads the changed files itself (`fetch-depth: 0`) and the PR body
from the event file (`$GITHUB_EVENT_PATH`), never from `${{ github.event.pull_request.body }}`
(untrusted text in a `run:` line); the live path stays off (`--live` never appears); it
repeats none of the gate's paths (one place: `mkc.eval.gate.GATE_PATHS`).

Pinned interfaces: the job name `eval-gate`; `check_workflows.REQUIRED_JOBS` names it, so
`problems()` reports `job 'eval-gate' missing`; a problem about the job names it in quotes
(`'eval-gate'`). The rule cases run on a tmp copy of `.github/` (as `test_workflow_checks_494`).
Before the job exists, the rule cases use a synthetic job built from the head's pinned actions.
"""

import importlib
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

JOB = "eval-gate"
HEADER = f"  {JOB}:\n"


def _ci_text() -> str:
    return (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def _pinned(text: str, action: str) -> str:
    match = re.search(rf"uses: ({re.escape(action)}@[0-9a-f]{{40}}[^\n]*)", text)
    assert match, f"the head ci.yml no longer pins {action}"
    return match.group(1)


def _synthetic(text: str) -> str:
    return (
        f"{HEADER}"
        "    runs-on: ubuntu-24.04\n"
        "    timeout-minutes: 15\n"
        "    defaults:\n"
        "      run:\n"
        "        working-directory: backend\n"
        "    steps:\n"
        f"      - uses: {_pinned(text, 'actions/checkout')}\n"
        "        with:\n"
        "          fetch-depth: 0\n"
        "          persist-credentials: false\n"
        f"      - uses: {_pinned(text, 'astral-sh/setup-uv')}\n"
        "        with:\n"
        '          version: "0.12.18"\n'
        "      - run: uv sync --locked\n"
        "      - name: Eval gate\n"
        '        run: uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"\n'
    )


def _with_job() -> str:
    """The head ci.yml with an `eval-gate` job: the head's own once it exists."""
    text = _ci_text()
    if JOB in check_workflows.ci_jobs(text):
        return text
    return text.rstrip("\n") + "\n\n" + _synthetic(text)


def _job(text: str) -> str:
    """The job's lines as they stand in `text` (no trailing blank lines)."""
    job = check_workflows.job_text(text, JOB).rstrip("\n")
    return job + "\n" if job else ""


def _new_problems(tmp_path: Path, text: str) -> list[str]:
    """The problems of `text` that the unchanged job does not have."""
    before = _problems(tmp_path / "before", _with_job())
    return [p for p in _problems(tmp_path / "after", text) if p not in before]


def _problems(root: Path, text: str) -> list[str]:
    shutil.copytree(ROOT / ".github", root / ".github")
    (root / ".github" / "workflows" / "ci.yml").write_text(text, encoding="utf-8")
    return check_workflows.problems(root)


# --- the head ----------------------------------------------------------------------------


def test_the_job_is_required() -> None:
    assert JOB in check_workflows.REQUIRED_JOBS


def test_the_head_has_the_job_and_passes_the_checks() -> None:
    assert JOB in check_workflows.ci_jobs(_ci_text())
    assert check_workflows.problems(ROOT) == []


def test_the_job_always_runs() -> None:
    job = check_workflows._strip_comments(_job(_ci_text()))
    assert job, "no eval-gate job"
    assert not re.search(r"^    if:", job, re.MULTILINE), "a job-level if: can skip it"
    assert "continue-on-error" not in job


def test_the_job_runs_the_gate_command_with_the_event_file() -> None:
    job = check_workflows._strip_comments(_job(_ci_text()))
    assert re.search(r"\bmkc eval gate\b", job)
    assert "GITHUB_EVENT_PATH" in job
    assert re.search(r"^\s*fetch-depth:\s*0\b", job, re.MULTILINE), "the diff needs the base"


def test_the_live_path_stays_off_in_ci() -> None:
    text = check_workflows._strip_comments(_ci_text())
    assert _job(_ci_text()), "no eval-gate job"
    assert "--live" not in text
    assert "github.event.pull_request.body" not in text


def test_the_job_repeats_none_of_the_gate_paths() -> None:
    gate = importlib.import_module("mkc.eval.gate")
    job = _job(_ci_text())
    assert job, "no eval-gate job"
    for prefixes in gate.GATE_PATHS.values():
        for prefix in prefixes:
            assert prefix not in job, f"{prefix}: the path list lives in mkc.eval.gate only"


# --- the check's rules (tmp copy of .github/) ---------------------------------------------


def test_a_missing_job_is_reported(tmp_path: Path) -> None:
    text = _with_job()
    without = text.replace(HEADER + _job(text), "", 1)
    assert JOB not in check_workflows.ci_jobs(without)
    assert f"{check_workflows.CI.as_posix()}: job '{JOB}' missing" in _problems(tmp_path, without)


@pytest.mark.parametrize(
    "line",
    [
        "    if: github.event_name == 'pull_request'\n",
        "    if: false\n",
        "    continue-on-error: true\n",
    ],
)
def test_a_job_that_can_skip_or_be_ignored_is_refused(tmp_path: Path, line: str) -> None:
    text = _with_job().replace(HEADER, HEADER + line, 1)
    found = _new_problems(tmp_path, text)
    assert any(f"'{JOB}'" in p for p in found), found


def test_the_live_flag_in_ci_is_refused(tmp_path: Path) -> None:
    text = _with_job()
    job = _job(text)
    text = text.replace(job, job.replace("mkc eval gate", "mkc eval gate --live", 1), 1)
    found = _new_problems(tmp_path, text)
    assert any(f"'{JOB}'" in p for p in found), found


def test_the_pr_body_in_a_run_line_is_refused(tmp_path: Path) -> None:
    text = _with_job()
    job = _job(text)
    step = '      - run: echo "${{ github.event.pull_request.body }}" > /tmp/body.md\n'
    found = _new_problems(tmp_path, text.replace(job, job.rstrip("\n") + "\n" + step, 1))
    assert found, "an untrusted PR body in a run line must be refused"
