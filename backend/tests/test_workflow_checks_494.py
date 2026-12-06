"""MKC-494 item 1: the published backend image is not built on a stale cached apt layer.

PR #493's review: the `image` job scans `mkc-backend:smoke` (built fresh by
`compose_smoke.sh`), while the `image` job's multi-arch build and the `publish` job build with
`cache-from: type=gha,scope=backend`. The apt layer's cache key is only its `RUN` text and the
pinned base, so the published image can carry an old apt layer while the scan stays green.

Coordinator ruling 2: both backend `docker/build-push-action` steps in `ci.yml` set
`no-cache-filters: runtime` (the runtime stage, with the apt layer, is rebuilt fresh; the
builder stage keeps the GHA cache), and `scripts/check_workflows.py` refuses a backend
build-push step with `cache-from` but no `no-cache-filters` that names `runtime`. These tests
encode that primary choice; if the development agent takes the ruling's fallback (scan the
pushed image), they change, with the reason in the PR body.

Pinned interface (the function exists today; no new names):

- `check_workflows.problems(root: Path) -> list[str]` on a tmp root holding a copy of
  `.github/`.
- A refused step yields a problem line that contains the token `no-cache-filters` and the
  job's name in quotes (`'image'` or `'publish'`).
- A backend build-push step is a step that uses `docker/build-push-action` with
  `context: backend`; the rule applies only when it has `cache-from`.

Every variant is built from a normalised baseline (the head's `ci.yml` with every
`no-cache-filters` line removed), so the tests hold before and after the fix.

Already green on the branch's first head (4 of 13): `test_head_workflow_passes` and the three
passing variants (the old check has no such rule, so it reports nothing for them; they guard
the new rule against over-correcting).
"""

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

CACHE_FROM = "          cache-from: type=gha,scope=backend\n"
NO_CACHE_LINE = re.compile(r"^[ \t]*no-cache-filters:.*\n", re.MULTILINE)
BUILD_PUSH = "docker/build-push-action@"
JOBS = ("image", "publish")


def _ci_text() -> str:
    return (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def _build_steps(text: str, job: str) -> list[str]:
    steps = check_workflows._steps(check_workflows.job_text(text, job))
    return [s for s in steps if BUILD_PUSH in s and "context: backend" in s]


def _baseline() -> str:
    text = NO_CACHE_LINE.sub("", _ci_text())
    for job in JOBS:
        steps = _build_steps(text, job)
        assert len(steps) == 1, f"job '{job}' no longer has one backend build-push step"
        assert CACHE_FROM in steps[0], f"job '{job}''s build-push step lost its cache-from"
    return text


def _with_filter(text: str, job: str, line: str) -> str:
    """Add `line` after the cache-from of `job`'s backend build-push step."""
    step = _build_steps(text, job)[0]
    return text.replace(step, step.replace(CACHE_FROM, CACHE_FROM + line, 1), 1)


def _problems(tmp_path: Path, text: str) -> list[str]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(text, encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "no-cache-filters" in p]


FILTER = "          no-cache-filters: runtime\n"


# --- the head -----------------------------------------------------------------------


def test_head_build_steps_keep_the_cache_and_rebuild_runtime():
    text = _ci_text()
    for job in JOBS:
        steps = _build_steps(text, job)
        assert len(steps) == 1, job
        assert CACHE_FROM in steps[0], f"job '{job}': keep the builder stage's GHA cache"
        assert re.search(r"^\s*no-cache-filters:[^\n#]*\bruntime\b", steps[0], re.MULTILINE), (
            f"job '{job}': the backend build-push step needs 'no-cache-filters: runtime'"
        )


def test_head_workflow_passes():
    assert [p for p in check_workflows.problems(ROOT) if "no-cache-filters" in p] == []


# --- the passing forms --------------------------------------------------------------


def test_both_steps_with_the_filter_pass(tmp_path):
    text = _baseline()
    for job in JOBS:
        text = _with_filter(text, job, FILTER)
    assert _problems(tmp_path, text) == []


def test_a_filter_list_naming_runtime_passes(tmp_path):
    text = _baseline()
    for job in JOBS:
        text = _with_filter(text, job, "          no-cache-filters: builder,runtime\n")
    assert _problems(tmp_path, text) == []


def test_a_step_without_cache_from_needs_no_filter(tmp_path):
    text = _baseline()
    text = _with_filter(text, "image", FILTER)
    step = _build_steps(text, "publish")[0]
    text = text.replace(step, step.replace(CACHE_FROM, "", 1), 1)
    assert _problems(tmp_path, text) == []


# --- the refused forms --------------------------------------------------------------


def test_no_filter_in_either_step_fails(tmp_path):
    found = _problems(tmp_path, _baseline())
    assert any("'image'" in p for p in found), found
    assert any("'publish'" in p for p in found), found


def test_filter_only_in_the_image_job_names_publish(tmp_path):
    found = _problems(tmp_path, _with_filter(_baseline(), "image", FILTER))
    assert any("'publish'" in p for p in found), found
    assert not any("'image'" in p for p in found), found


def test_filter_only_in_the_publish_job_names_image(tmp_path):
    found = _problems(tmp_path, _with_filter(_baseline(), "publish", FILTER))
    assert any("'image'" in p for p in found), found
    assert not any("'publish'" in p for p in found), found


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("          no-cache-filters: builder\n", id="other-stage"),
        pytest.param("          # no-cache-filters: runtime\n", id="commented-out"),
        pytest.param("          no-cache-filters: runtimes\n", id="not-the-stage-name"),
        pytest.param("          no-cache-filters:\n", id="empty"),
    ],
)
def test_a_filter_that_does_not_name_runtime_fails(tmp_path, line):
    text = _with_filter(_baseline(), "image", FILTER)
    found = _problems(tmp_path, _with_filter(text, "publish", line))
    assert any("'publish'" in p for p in found), (line, found)


def test_the_text_in_a_neighbouring_run_step_does_not_count(tmp_path):
    text = _with_filter(_baseline(), "image", FILTER)
    marker = "      - name: Show both tags and their platforms (evidence for MKC-8)\n"
    marker += "        run: |\n"
    assert marker in text
    text = text.replace(marker, marker + "          echo 'no-cache-filters: runtime'\n", 1)
    found = _problems(tmp_path, text)
    assert any("'publish'" in p for p in found), found
