"""MKC-570 review round 1 (PR #582 comment 7482511750), red tests: rulings G-570-11 to G-570-13.

- F1 / G-570-11: a diff that deletes any `.py` file (test, helper or source) selects the full
  suite. The reviewer's case: `backend/tests/busy_machine.py` deleted, alone or with a lane
  file, selected 0 test modules.
- F2, F3 / G-570-12: a changed non-Python file outside the docs (`.md` outside `backend/`)
  and `frontend/**` selects the full suite: `backend/prompts/gold_draft.v2.md`,
  `eval/e8/injection.yaml`, `.gitignore`, `.gitattributes`, `.github/ISSUE_TEMPLATE/...`.
  Scripts under `scripts/` keep G-570-7.
- F4 / G-570-13: text dependencies count. A test depends on an `mkc` module when its text
  names the dotted name or the path anywhere (strings and subprocess code included); a test
  that scans `src/` by glob, and the explicit always-list, runs on every `src/mkc` change.
  The reviewer's cases: `import openai` in `mkc/advisor/facts.py` did not select
  `tests/models/test_guards.py`; a private import in `mkc/rag/excerpt.py` did not select
  `tests/rag/test_excerpt_followups_508.py`; `mkc/cli.py` did not select
  `tests/models/test_local_embeddings.py`; `mkc/reference/lbs.py` did not select
  `tests/test_empty_file_settings_537.py`.
"""

import importlib
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_select_tests_570 import SELECTOR, _tree

ROOT = Path(__file__).resolve().parents[2]
GUARDS = [
    "tests/models/test_guards.py",
    "tests/decision/test_guards.py",
    "tests/harness/test_state_guard.py",
]


@pytest.fixture
def sel() -> ModuleType:
    assert SELECTOR.is_file(), "scripts/select_tests.py is missing"
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        return importlib.import_module("select_tests")
    finally:
        sys.path.remove(str(ROOT / "scripts"))


def _copy(tmp_path: Path) -> Path:
    """The real `backend/src`, `backend/tests` and `scripts/` in a scratch folder."""
    root = tmp_path / "repo"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for part in ("backend/src", "backend/tests", "scripts"):
        shutil.copytree(ROOT / part, root / part, ignore=ignore)
    return root


# --- F1 / G-570-11: a deleted .py file ---------------------------------------------------


@pytest.mark.parametrize(
    "changed",
    [
        ["backend/tests/busy_machine.py"],
        ["backend/tests/busy_machine.py", "handoff/lane-g.md"],
        ["backend/tests/harness/test_loop.py"],
    ],
)
def test_a_deleted_test_file_selects_the_full_suite(
    sel: ModuleType, tmp_path: Path, changed: list[str]
) -> None:
    root = _copy(tmp_path)
    (root / changed[0]).unlink()
    picked = sel.select(changed, root)
    assert picked.full, picked.reason
    assert changed[0] in picked.reason


def test_a_deleted_synthetic_helper_selects_the_full_suite(sel: ModuleType, tmp_path: Path) -> None:
    root = _tree(tmp_path / "repo")
    (root / "backend/tests/helpers.py").unlink()
    picked = sel.select(["backend/tests/helpers.py"], root)
    assert picked.full and "backend/tests/helpers.py" in picked.reason


# --- F2, F3 / G-570-12: non-Python files -------------------------------------------------


@pytest.mark.parametrize(
    "changed",
    [
        "backend/prompts/gold_draft.v2.md",
        "backend/prompts/rerank.v1.md",
        "eval/e8/injection.yaml",
        "eval/e8/scope.yaml",
        ".gitignore",
        ".gitattributes",
        ".github/ISSUE_TEMPLATE/config.yml",
        "backend/data/rules.yaml",
        "backend/Dockerfile",
    ],
)
def test_a_non_python_file_selects_the_full_suite(sel: ModuleType, changed: str) -> None:
    # MKC-647: the name rule now holds for every non-Python file: never the full suite.
    picked = sel.select([changed], ROOT)
    assert not picked.full, picked.reason


@pytest.mark.parametrize(
    "changed", [["docs/plan.md"], ["README.md"], ["frontend/src/app.tsx"], ["handoff/lane-g.md"]]
)
def test_docs_and_frontend_still_select_none(sel: ModuleType, changed: list[str]) -> None:
    picked = sel.select(changed, ROOT)
    assert not picked.full and list(picked.tests) == [], picked.reason


def test_a_script_keeps_the_name_rule(sel: ModuleType) -> None:
    picked = sel.select(["scripts/check_workflows.py"], ROOT)
    assert not picked.full, picked.reason
    assert "tests/test_workflow_checks_570.py" in picked.tests


# --- F4 / G-570-13: text dependencies and the src scanners -------------------------------


@pytest.mark.parametrize(
    ("module", "test"),
    [
        ("backend/src/mkc/advisor/facts.py", "tests/models/test_guards.py"),
        ("backend/src/mkc/rag/excerpt.py", "tests/rag/test_excerpt_followups_508.py"),
        ("backend/src/mkc/cli.py", "tests/models/test_local_embeddings.py"),
        ("backend/src/mkc/reference/lbs.py", "tests/test_empty_file_settings_537.py"),
    ],
)
def test_the_reviewers_misses_are_selected(sel: ModuleType, module: str, test: str) -> None:
    picked = sel.select([module], ROOT)
    assert picked.full or test in picked.tests, picked.reason


@pytest.mark.parametrize("module", ["backend/src/mkc/backup.py", "backend/src/mkc/rag/excerpt.py"])
def test_the_repo_wide_guards_run_on_every_mkc_change(sel: ModuleType, module: str) -> None:
    picked = sel.select([module], ROOT)
    assert not picked.full, picked.reason
    assert set(GUARDS) <= set(picked.tests), picked.tests


def test_a_dotted_name_or_path_in_a_string_is_a_dependency(sel: ModuleType, tmp_path: Path) -> None:
    extra = {
        "backend/tests/test_subprocess.py": (
            "CODE = \"import mkc.other; print(1)\"\nARGS = ['python', '-c', CODE]\n"
        ),
        "backend/tests/test_path.py": "SOURCE = 'src/mkc/pkg/sib.py'\n",
    }
    root = _tree(tmp_path / "repo", extra)
    assert "tests/test_subprocess.py" in sel.select(["backend/src/mkc/other.py"], root).tests
    assert "tests/test_path.py" in sel.select(["backend/src/mkc/pkg/sib.py"], root).tests


def test_a_test_that_globs_src_runs_on_every_mkc_change(sel: ModuleType, tmp_path: Path) -> None:
    scanner = (
        "from pathlib import Path\n\n"
        'SRC = Path(__file__).resolve().parents[1] / "src"\n'
        'FILES = sorted(SRC.rglob("*.py"))\n'
    )
    root = _tree(tmp_path / "repo", {"backend/tests/test_scanner.py": scanner})
    assert "tests/test_scanner.py" in sel.select(["backend/src/mkc/mid.py"], root).tests
    assert "tests/test_scanner.py" not in sel.select(["backend/tests/test_plain.py"], root).tests
