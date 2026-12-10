"""MKC-647: no full-suite run unless someone starts one by hand (the user, 10.12.2026).

- `backend-full` runs only on `workflow_dispatch` (the `ci.yml` trigger lists it); a push or
  a label no longer starts it, and `check_workflows.py` refuses those conditions.
- `publish` no longer needs `backend-full`; on a push to `main` the `backend` job runs the
  tests selected against the first parent (`HEAD^1`), on a PR against `origin/main`.
- The `pull_request` trigger needs no `labeled` type.
- AGENTS.md names no `full-tests` label; the review agent starts on green required checks.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_agents  # noqa: E402
import check_workflows  # noqa: E402

CI = ROOT / ".github" / "workflows" / "ci.yml"
BY_HAND = "github.event_name == 'workflow_dispatch'"
OLD_IF = (
    "github.event_name == 'push' || contains(github.event.pull_request.labels.*.name, 'full-tests')"
)
BASE_ENV = "SELECT_BASE: ${{ github.event_name == 'push' && 'HEAD^1' || 'origin/main' }}"


def _ci() -> str:
    return CI.read_text(encoding="utf-8")


def _problems(tmp_path: Path, text: str) -> list[str]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(text, encoding="utf-8")
    return check_workflows.problems(tmp_path)


def test_backend_full_runs_only_when_started_by_hand() -> None:
    job = check_workflows.job_text(_ci(), "backend-full")
    assert re.search(r"^    if: (.*)$", job, re.M).group(1) == BY_HAND  # type: ignore[union-attr]
    on = _ci().split("\njobs:", 1)[0]
    assert re.search(r"^  workflow_dispatch:", on, re.M), "ci.yml has no workflow_dispatch"


def test_a_push_or_label_condition_is_refused(tmp_path: Path) -> None:
    text = _ci().replace(f"    if: {BY_HAND}\n", f"    if: {OLD_IF}\n", 1)
    assert text != _ci()
    found = _problems(tmp_path, text)
    assert [p for p in found if "'backend-full'" in p and "workflow_dispatch" in p], found


def test_publish_does_not_need_backend_full() -> None:
    job = check_workflows.job_text(_ci(), "publish")
    needs = re.search(r"^    needs:\s*\[([^\]]*)\]", job, re.M)
    assert needs and "backend-full" not in needs.group(1), needs


def test_the_selected_tests_run_on_a_push_against_the_first_parent() -> None:
    steps = [
        s
        for s in check_workflows._steps(check_workflows.job_text(_ci(), "backend"))
        if "select_tests.py" in s
    ]
    assert steps
    for step in steps:
        assert "if: github.event_name == 'pull_request' || github.event_name == 'push'" in step
        assert BASE_ENV in step, step
        assert '--base "$SELECT_BASE"' in step, step


def test_the_pull_request_trigger_has_no_labeled_type() -> None:
    on = _ci().split("\njobs:", 1)[0]
    assert "labeled" not in on


def test_the_head_passes_both_checks() -> None:
    assert check_workflows.problems(ROOT) == []
    assert check_agents.problems(ROOT) == []


def test_agents_names_no_full_tests_label() -> None:
    assert "full-tests" not in (ROOT / "AGENTS.md").read_text(encoding="utf-8")


def test_a_selected_step_with_another_base_is_refused(tmp_path: Path) -> None:
    # PR #648 review: `SELECT_BASE: HEAD` would select no tests with no error.
    text = _ci().replace(BASE_ENV, "SELECT_BASE: HEAD", 1)
    assert text != _ci()
    found = _problems(tmp_path, text)
    assert [p for p in found if "'backend'" in p and "SELECT_BASE" in p], found


def test_a_hand_started_run_has_its_own_concurrency_group() -> None:
    # PR #648 review: a dispatch on main must not cancel the push run on main (or publish).
    group = re.search(r"^concurrency:\n  group: (.*)$", _ci(), re.M)
    assert group and "github.event_name" in group.group(1), group
