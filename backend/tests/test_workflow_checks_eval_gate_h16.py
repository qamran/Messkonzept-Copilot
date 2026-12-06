"""MKC-35 (CI eval gate), ruling H16: no step of the `eval-gate` job may have an `if:`.

A step-level `if:` could skip the gate's step while the job still passes, so the required
check would be green without running the gate (the mutation pass's M33). Both spellings are
refused: `- if:` as the step's first key and `if:` among its keys. A comment is not a step.
The cases reuse the red tests' tmp copy of `.github/` (`test_workflow_checks_eval_gate`).
"""

from pathlib import Path

import pytest

from tests.test_workflow_checks_eval_gate import JOB, _job, _new_problems, _with_job

STEP = "      - name: Eval gate\n"


@pytest.mark.parametrize(
    "new",
    [
        STEP + "        if: github.event_name == 'push'\n",
        "      - if: false\n        name: Eval gate\n",
        STEP + "        if: ${{ always() && false }}\n",
    ],
)
def test_an_if_on_a_step_of_the_job_is_refused(tmp_path: Path, new: str) -> None:
    text = _with_job()
    job = _job(text)
    assert STEP in job, "the head job no longer has the 'Eval gate' step"
    found = _new_problems(tmp_path, text.replace(job, job.replace(STEP, new, 1), 1))
    assert any(f"'{JOB}'" in p and "step" in p for p in found), found


def test_a_commented_if_is_no_step_if(tmp_path: Path) -> None:
    text = _with_job()
    job = _job(text)
    new = STEP + "        # if: false (an idea, not a step key)\n"
    assert _new_problems(tmp_path, text.replace(job, job.replace(STEP, new, 1), 1)) == []
