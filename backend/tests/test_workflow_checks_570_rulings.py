"""MKC-570 (lane G, ruling G-570-8), red tests by the development agent: `ci.yml`.

- MKC-647 (decision 303): every `backend` step that runs pytest or the selector has
  `if: github.event_name == 'pull_request' || github.event_name == 'push'` (on a push to
  `main`, the tests selected against `HEAD^1`); `backend-full` runs only by hand.
- In `backend`, tier B (the LangGraph tests) runs only when the selector says so
  (`select_tests.py --tier-b`); `backend-full` always runs it, and a `backend-full` job
  without the tier B step is refused.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

CI = ROOT / ".github" / "workflows" / "ci.yml"
PR_OR_PUSH = re.compile(
    r"^        if: github\.event_name == 'pull_request' \|\| github\.event_name == 'push'\s*$",
    re.M,
)


def _job(name: str) -> str:
    return check_workflows.job_text(CI.read_text(encoding="utf-8"), name)


def test_backend_runs_only_selected_tests_on_a_pr_or_a_push() -> None:
    # MKC-647: on a push to main the steps run too (selected against HEAD^1), never on
    # workflow_dispatch (`backend-full` runs the whole suite there).
    steps = [
        s
        for s in check_workflows._steps(_job("backend"))
        if "pytest" in check_workflows._strip_comments(s) or "select_tests" in s
    ]
    assert steps, "the backend job has no selected-tests step"
    assert all(PR_OR_PUSH.search(s) for s in steps), steps


def test_backend_runs_tier_b_only_when_the_selector_says_so() -> None:
    job = check_workflows._strip_comments(_job("backend"))
    assert "MKC_TEST_LANGGRAPH=1" in job
    assert "--tier-b" in job


def test_backend_full_always_runs_tier_b() -> None:
    steps = check_workflows._steps(_job("backend-full"))
    tier_b = [s for s in steps if "MKC_TEST_LANGGRAPH=1" in s]
    assert len(tier_b) == 1 and "if:" not in tier_b[0], tier_b


def test_a_backend_full_job_without_tier_b_is_refused(tmp_path: Path) -> None:
    text = CI.read_text(encoding="utf-8")
    job = _job("backend-full")
    without = re.sub(r"^      - run: MKC_TEST_LANGGRAPH=1 .*\n", "", job, count=1, flags=re.M)
    assert without != job
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    ci = tmp_path / ".github" / "workflows" / "ci.yml"
    ci.write_text(text.replace(job, without, 1), encoding="utf-8")
    found = check_workflows.problems(tmp_path)
    assert [p for p in found if "'backend-full'" in p and "tier B" in p], found


def test_backend_full_steps_have_no_if(tmp_path: Path) -> None:
    text = CI.read_text(encoding="utf-8")
    job = _job("backend-full")
    gated = job.replace(
        "      - run: uv run pytest -v\n",
        "      - run: uv run pytest -v\n        if: github.event_name == 'push'\n",
        1,
    )
    assert gated != job
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    ci = tmp_path / ".github" / "workflows" / "ci.yml"
    ci.write_text(text.replace(job, gated, 1), encoding="utf-8")
    found = check_workflows.problems(tmp_path)
    assert [p for p in found if "'backend-full'" in p and "if:" in p], found
