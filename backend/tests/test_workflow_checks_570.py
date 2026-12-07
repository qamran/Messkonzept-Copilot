"""MKC-570 (lane G, rulings G-570-1 and G-570-2), red tests: `ci.yml` rules in
`scripts/check_workflows.py`.

- The `backend` job runs the selector (`scripts/select_tests.py`) and no longer the whole
  suite (`uv run pytest -v` is not one of its steps); its checkout has `fetch-depth: 0`, or
  the selector can't read the base and falls back to the full suite on every run.
- A `backend-full` job exists. Its job-level `if:` is exactly BACKEND_FULL_IF (bare or in
  `${{ }}`): the whole suite on every push (the workflow runs on pushes to `main` only) and on
  a PR with the label `full-tests`, never otherwise. It runs `uv run pytest -v`, no selector,
  and has no `continue-on-error`.
- `pull_request` lists the `labeled` type, so adding the label starts a run.
- `publish` needs `backend-full` (on `main` the selected `backend` job may run no tests).
- `paths` filters stay refused.

A refusal names the job in quotes (`'backend'`, `'backend-full'`, `'publish'`) as the other
workflow tests pin. Each variant mutates a tmp copy of `.github/`.
"""

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

CI = ROOT / ".github" / "workflows" / "ci.yml"
BACKEND_FULL_IF = (
    "github.event_name == 'push' || contains(github.event.pull_request.labels.*.name, 'full-tests')"
)
TIER_B = (
    "MKC_TEST_LANGGRAPH=1 uv run --with langgraph==1.2.25 pytest "
    "tests/eval/test_e4_langgraph_arm.py tests/eval/test_e4_langgraph_e4.py "
    "tests/eval/test_e4_langgraph_mutation_gaps.py -q"
)
JOB_HEAD = """    runs-on: ubuntu-24.04
    timeout-minutes: 15
    services:
      db:
        image: pgvector/pgvector:pg17
        env:
          POSTGRES_USER: mkc
          POSTGRES_PASSWORD: mkc
          POSTGRES_DB: mkc
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U mkc -d mkc"
          --health-interval 2s
          --health-timeout 5s
          --health-retries 30
    env:
      DATABASE_URL: postgresql://mkc:mkc@127.0.0.1:5432/mkc
    defaults:
      run:
        working-directory: backend
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d # v10.4.0
        with:
          version: "0.12.18"
      - run: uv sync --locked
"""
# The `backend` job as it stood at `ecbb033` (the whole suite on every run, no selector).
OLD_BACKEND = (
    "  backend:\n"
    + JOB_HEAD
    + "      - run: uv run ruff check .\n"
    + "      - run: uv run ruff format --check .\n"
    + "      - run: uv run mypy\n"
    + "      - run: uv run pytest -v\n"
    + f"      - run: {TIER_B}\n"
)
GOOD_FULL = (
    "  backend-full:\n"
    + f"    if: {BACKEND_FULL_IF}\n"
    + JOB_HEAD
    + "      - run: uv run pytest -v\n"
    + f"      - run: {TIER_B}\n"
)
OLD_ON = "on:\n  pull_request:\n    branches: [main]\n  push:\n    branches: [main]\n"


def _head() -> str:
    return CI.read_text(encoding="utf-8")


def _set_job(text: str, name: str, block: str | None) -> str:
    """`text` with job `name` replaced by `block` (added before `publish` when missing,
    removed when `block` is None)."""
    body = check_workflows.job_text(text, name)
    old = f"  {name}:\n{body}" if name in check_workflows.ci_jobs(text) else None
    new = "" if block is None else block.rstrip("\n") + "\n\n"
    if old is not None:
        assert old in text + "\n"
        return (text + "\n").replace(old, new, 1)
    assert "\n  publish:\n" in text
    return text.replace("\n  publish:\n", f"\n{new}  publish:\n", 1)


def _problems(tmp_path: Path, text: str) -> list[str]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(text, encoding="utf-8")
    return check_workflows.problems(tmp_path)


def _naming(problems: list[str], job: str, *words: str) -> list[str]:
    return [p for p in problems if f"'{job}'" in p and all(w in p for w in words)]


# --- the head ----------------------------------------------------------------------------


def test_the_head_has_a_backend_full_job() -> None:
    assert "backend-full" in check_workflows.ci_jobs(_head())


def test_the_head_backend_job_runs_the_selector_not_the_whole_suite() -> None:
    job = check_workflows._strip_comments(check_workflows.job_text(_head(), "backend"))
    assert "scripts/select_tests.py" in job
    assert not re.search(r"^\s*- run: uv run pytest -v\s*$", job, re.M), job


def test_the_head_passes_every_workflow_check() -> None:
    assert check_workflows.problems(ROOT) == []


# --- the backend job ---------------------------------------------------------------------


def test_a_backend_job_without_the_selector_is_refused(tmp_path: Path) -> None:
    found = _problems(tmp_path, _set_job(_head(), "backend", OLD_BACKEND))
    assert _naming(found, "backend", "select_tests"), found


def test_a_backend_checkout_without_full_history_is_refused(tmp_path: Path) -> None:
    head = _head()
    job = check_workflows.job_text(head, "backend")
    shallow, n = re.subn(r"^ +fetch-depth: 0\b.*\n", "", job, flags=re.M)
    assert n == 1, "the head's backend checkout has no fetch-depth: 0"
    found = _problems(tmp_path, head.replace(job, shallow, 1))
    assert _naming(found, "backend", "fetch-depth"), found


# --- the backend-full job ----------------------------------------------------------------


def test_a_missing_backend_full_job_is_refused(tmp_path: Path) -> None:
    found = _problems(tmp_path, _set_job(_head(), "backend-full", None))
    assert _naming(found, "backend-full"), found


@pytest.mark.parametrize("condition", [BACKEND_FULL_IF, "${{ " + BACKEND_FULL_IF + " }}"])
def test_the_pinned_backend_full_job_is_accepted(tmp_path: Path, condition: str) -> None:
    job = GOOD_FULL.replace(BACKEND_FULL_IF, condition, 1)
    found = _problems(tmp_path, _set_job(_head(), "backend-full", job))
    assert _naming(found, "backend-full") == [], found


BAD_IFS = {
    "no if": None,
    "push only": "github.event_name == 'push'",
    "label only": "contains(github.event.pull_request.labels.*.name, 'full-tests')",
    "always": "always()",
    "every PR": "github.event_name == 'pull_request' || github.event_name == 'push'",
    "other label": BACKEND_FULL_IF.replace("'full-tests'", "'full-test'"),
    "or true": BACKEND_FULL_IF + " || true",
}


@pytest.mark.parametrize("variant", BAD_IFS)
def test_backend_full_runs_only_on_push_or_the_label(tmp_path: Path, variant: str) -> None:
    condition = BAD_IFS[variant]
    old = f"    if: {BACKEND_FULL_IF}\n"
    job = GOOD_FULL.replace(old, "" if condition is None else f"    if: {condition}\n", 1)
    found = _problems(tmp_path, _set_job(_head(), "backend-full", job))
    assert _naming(found, "backend-full"), (variant, found)


@pytest.mark.parametrize(
    ("variant", "step"),
    [
        ("selector", "      - run: uv run pytest -v $(python3 ../scripts/select_tests.py)\n"),
        ("subset", "      - run: uv run pytest -v tests/api\n"),
        ("no pytest", "      - run: uv run mypy\n"),
    ],
)
def test_backend_full_must_run_the_whole_suite(tmp_path: Path, variant: str, step: str) -> None:
    job = GOOD_FULL.replace("      - run: uv run pytest -v\n", step, 1)
    found = _problems(tmp_path, _set_job(_head(), "backend-full", job))
    assert _naming(found, "backend-full"), (variant, found)


def test_backend_full_may_not_continue_on_error(tmp_path: Path) -> None:
    job = GOOD_FULL.replace("    runs-on:", "    continue-on-error: true\n    runs-on:", 1)
    found = _problems(tmp_path, _set_job(_head(), "backend-full", job))
    assert _naming(found, "backend-full"), found


# --- triggers, publish and paths ---------------------------------------------------------


def test_a_pull_request_trigger_without_labeled_is_refused(tmp_path: Path) -> None:
    head = _head()
    block = re.search(r"^on:\n(?:  .*\n|    .*\n)*", head, re.M)
    assert block, "the head's ci.yml has no on: block"
    found = _problems(tmp_path, head.replace(block.group(0), OLD_ON, 1))
    assert [p for p in found if "labeled" in p], found


def test_publish_must_need_backend_full(tmp_path: Path) -> None:
    head = _head()
    needs = re.search(r"^    needs: \[([^\]]*)\]", check_workflows.job_text(head, "publish"), re.M)
    assert needs and "backend-full" in needs.group(1), "publish does not need backend-full"
    without = ", ".join(n.strip() for n in needs.group(1).split(",") if n.strip() != "backend-full")
    found = _problems(tmp_path, head.replace(needs.group(0), f"    needs: [{without}]", 1))
    assert _naming(found, "publish", "backend-full"), found


def test_a_paths_filter_stays_refused(tmp_path: Path) -> None:
    head = _head()
    assert "  pull_request:\n" in head
    text = head.replace("  pull_request:\n", "  pull_request:\n    paths: ['backend/**']\n", 1)
    assert [p for p in _problems(tmp_path, text) if "paths filter" in p]
