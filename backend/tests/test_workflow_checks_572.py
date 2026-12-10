"""MKC-572.6 (#592; the PR #582 review note 2), red tests: tight pins on CI's test jobs.

`scripts/check_workflows.py` accepted loose spellings that would let a failing test pass:
- the `backend` job's step "pytest, the selected tests": `|| true`, `continue-on-error`,
  `if: false` (or any other `if:`), or an `echo` in place of the full-suite branch. Its
  `run:` block is now pinned exactly (SELECTED_RUN) and its `if:` is exactly
  `github.event_name == 'pull_request' || github.event_name == 'push'` (MKC-647: STEP_IF
  changed with it); `continue-on-error` is refused anywhere in the job;
- `PYTEST_ADDOPTS` or `MKC_SKIP_DB_TESTS` set in `backend` or `backend-full` (job or step
  env, or inline), which would deselect or skip tests.

Each variant mutates a tmp copy of `.github/`.
"""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

CI = ROOT / ".github" / "workflows" / "ci.yml"
UV_RUN = "            uv run pytest -v\n          elif"
SELECTED = '            uv run pytest -v $(cat "$sel") || [ $? -eq 5 ]\n'
# MKC-647: the step runs on a PR and on a push to main (the selected tests against HEAD^1).
STEP_COND = "github.event_name == 'pull_request' || github.event_name == 'push'"
STEP_IF = (
    f"        if: {STEP_COND}\n        env:\n"
    "          SELECT_BASE: ${{ github.event_name == 'push' && 'HEAD^1' || 'origin/main' }}\n"
    "        run: |\n          sel="
)


def _head() -> str:
    return CI.read_text(encoding="utf-8")


def _problems(tmp_path: Path, text: str) -> list[str]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(text, encoding="utf-8")
    return check_workflows.problems(tmp_path)


def _once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def _backend_refusals(found: list[str], job: str = "backend") -> list[str]:
    return [p for p in found if f"job '{job}'" in p]


def test_the_head_passes() -> None:
    assert check_workflows.problems(ROOT) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (SELECTED, '            uv run pytest -v $(cat "$sel") || true\n'),
        (UV_RUN, "            echo uv run pytest -v\n          elif"),
        (UV_RUN, "            uv run pytest -v || true\n          elif"),
        (STEP_IF, STEP_IF.replace(STEP_COND, "false", 1)),
        (STEP_IF, STEP_IF.replace(STEP_COND, "github.event_name == 'push'", 1)),
        (
            STEP_IF,
            STEP_IF.replace("        env:\n", "        continue-on-error: true\n        env:\n", 1),
        ),
    ],
    ids=[
        "selected-or-true",
        "echo-full-suite",
        "full-suite-or-true",
        "if-false",
        "if-push",
        "continue-on-error",
    ],
)
def test_a_loose_selected_step_is_refused(tmp_path: Path, old: str, new: str) -> None:
    found = _problems(tmp_path, _once(_head(), old, new))
    assert _backend_refusals(found), found


@pytest.mark.parametrize("variable", ["PYTEST_ADDOPTS", "MKC_SKIP_DB_TESTS"])
@pytest.mark.parametrize("job", ["backend", "backend-full"])
def test_a_job_env_that_skips_tests_is_refused(tmp_path: Path, job: str, variable: str) -> None:
    head = _head()
    block = check_workflows.job_text(head, job)
    env = "    env:\n      DATABASE_URL: postgresql://mkc:mkc@127.0.0.1:5432/mkc\n"
    assert block.count(env) == 1, job
    value = "-k not_db" if variable == "PYTEST_ADDOPTS" else "1"
    new_block = block.replace(env, env + f'      {variable}: "{value}"\n')
    found = _problems(tmp_path, _once(head, block, new_block))
    assert [p for p in _backend_refusals(found, job) if variable in p], found


def test_an_inline_skip_in_backend_full_is_refused(tmp_path: Path) -> None:
    head = _head()
    block = check_workflows.job_text(head, "backend-full")
    new_block = _once(
        block,
        "      - run: uv run pytest -v\n",
        '      - run: uv run pytest -v\n        env:\n          MKC_SKIP_DB_TESTS: "1"\n',
    )
    found = _problems(tmp_path, _once(head, block, new_block))
    assert [p for p in _backend_refusals(found, "backend-full") if "MKC_SKIP_DB_TESTS" in p], found
