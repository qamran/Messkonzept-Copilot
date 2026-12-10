"""MKC-647: a non-Python file selects the tests that name it, never the full suite.

The user, 10.12.2026: no full-suite runs unless started by hand. A non-Python file (a prompt,
`models.yaml`, `backend/data/*`, `eval/**`, a workflow other than `ci.yml`, a Dockerfile)
selects every module whose text names its file name, or else its stem (the part before the
first dot: `infer_lbs` for `infer_lbs.v1.md`), and their importers. When nothing names it,
no tests, and the summary line names the file. Shared files keep the full suite.
"""

import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_select_tests_570 import _tree
from tests.test_select_tests_570_rulings import EXTRA

ROOT = Path(__file__).resolve().parents[2]


def test_the_models_file_selects_the_tests_it_broke_in_pr_646(sel: ModuleType) -> None:
    picked = sel.select(["backend/src/mkc/models/models.yaml", "docs/x.md"], ROOT)
    assert not picked.full, picked.reason
    assert {
        "tests/extraction/test_mkc28_settings.py",
        "tests/models_admin/test_api_refusals.py",
    } <= set(picked.tests)


@pytest.mark.parametrize(
    "changed",
    [
        "backend/prompts/gold_draft.v2.md",
        "eval/e8/injection.yaml",
        "backend/data/rules.yaml",
        "backend/Dockerfile",
        ".github/workflows/cd.yml",
    ],
)
def test_a_non_python_file_of_the_real_tree_selects_a_subset(sel: ModuleType, changed: str) -> None:
    picked = sel.select([changed], ROOT)
    assert not picked.full, picked.reason
    assert picked.tests, picked.reason


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        ("backend/data/rules.yaml", ["tests/test_names_data.py"]),
        ("backend/prompts/infer_lbs.v1.md", ["tests/test_names_prompt.py"]),
    ],
)
def test_a_non_python_file_selects_the_tests_that_name_it(
    sel: ModuleType, tree: Path, changed: str, expected: list[str]
) -> None:
    picked = sel.select([changed], tree)
    assert not picked.full and list(picked.tests) == expected, picked.reason


def test_the_stem_names_a_versioned_file(sel: ModuleType, tree: Path) -> None:
    (tree / "backend/prompts/extract.v3.md").write_text("# p\n", encoding="utf-8")
    (tree / "backend/tests/test_loads_extract.py").write_text(
        'NAME = "extract"\n', encoding="utf-8"
    )
    picked = sel.select(["backend/prompts/extract.v3.md"], tree)
    assert "tests/test_loads_extract.py" in picked.tests, picked.reason


@pytest.mark.parametrize("changed", ["backend/data/unnamed.json", "scripts/check_lonely.py"])
def test_an_unnamed_file_selects_no_tests_and_says_so(
    sel: ModuleType, tree: Path, changed: str
) -> None:
    (tree / changed).parent.mkdir(parents=True, exist_ok=True)
    if not (tree / changed).exists():
        (tree / changed).write_text("x\n", encoding="utf-8")
    picked = sel.select([changed], tree)
    assert not picked.full and list(picked.tests) == [], picked.reason
    assert changed in picked.reason and "no test or module names it" in picked.reason


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return _tree(tmp_path / "repo", EXTRA)


@pytest.fixture(scope="module")
def sel() -> ModuleType:
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        return importlib.import_module("select_tests")
    finally:
        sys.path.remove(str(ROOT / "scripts"))


# --- review round 1 (PR #648): the real misses --------------------------------------------


def test_a_prompt_selects_the_test_that_reads_it_by_version(sel: ModuleType) -> None:
    # `mkc/gold/draft.py` holds `"gold_draft.v2"`; the loader adds `.md`.
    picked = sel.select(["backend/prompts/gold_draft.v2.md"], ROOT)
    assert "tests/gold/test_gold_draft_legend.py" in picked.tests, picked.reason


def test_a_file_selects_the_tests_of_a_module_naming_a_file_beside_it(sel: ModuleType) -> None:
    # `mkc/eval/e6.py` names `candidates.yaml`; the test builds `candidates-<provider>.yaml`.
    picked = sel.select(["eval/e6/candidates-openrouter.yaml"], ROOT)
    assert "tests/eval/test_e6_candidate_list.py" in picked.tests, picked.reason


# --- review round 2 (PR #648): a module naming the stem and the folder apart ---------------


@pytest.mark.parametrize(
    ("changed", "reader"),
    [
        ("eval/e8/injection.yaml", "tests/eval/test_e8_sets.py"),
        ("eval/e8/triage.yaml", "tests/eval/test_e8_sets.py"),
        ("eval/e3/stromnetz-berlin.yaml", "tests/eval/test_e3_sets.py"),
    ],
)
def test_a_module_naming_the_stem_and_the_folder_apart_selects_its_tests(
    sel: ModuleType, changed: str, reader: str
) -> None:
    # `mkc/eval/e8_sets.py` holds `"injection"` (SET_NAMES) and `eval_path("e8")`.
    picked = sel.select([changed], ROOT)
    assert reader in picked.tests, picked.reason
