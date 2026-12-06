"""MKC-35 (CI eval gate), the test agent's gap tests from the mutation pass (ruling H7).

The `eval-gate` rules of `check_workflows.py` that no red test changed one at a time: a job
without `fetch-depth: 0`, without the event file, or running another command is refused.
The cases reuse the red tests' tmp copy of `.github/` (`test_workflow_checks_eval_gate`).
"""

from pathlib import Path

import pytest

from tests.test_workflow_checks_eval_gate import JOB, _job, _new_problems, _with_job


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("fetch-depth: 0", "fetch-depth: 1"),
        ('--event "$GITHUB_EVENT_PATH"', "--event event.json"),
        ("mkc eval gate", "mkc eval run"),
    ],
)
def test_a_job_that_loses_a_needed_part_is_refused(tmp_path: Path, old: str, new: str) -> None:
    text = _with_job()
    job = _job(text)
    assert old in job, f"the head job no longer has {old!r}"
    found = _new_problems(tmp_path, text.replace(job, job.replace(old, new), 1))
    assert any(f"'{JOB}'" in p for p in found), found
