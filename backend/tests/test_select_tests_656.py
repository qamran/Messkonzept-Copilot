"""MKC-656 (lane W), red tests: `scripts/select_tests.py` selects tighter for data files.

The three notes of the PR #648 review:

1. The "naming apart" rule (a module whose code holds the file's stem and its folder's name
   as two whole strings, `"injection"` and `eval_path("e8")`) must not fire when the stem
   equals the folder's name (`models/models.yaml`): one string then satisfies both halves,
   so `models.yaml` selected every test that imports a module holding `"models"` (376 of
   the real suite).
2. A CLI module that holds a generic file stem and a folder name as option strings
   (`mkc.cli`: `"items"`, `"e4"`) is no namer of `eval/e4/items.yaml`: it must not widen
   that file's selection to every test importing `mkc.cli`.
3. The selector's module docstring states the stem-and-folder pair rule and its guard.

A real pair (`"injection"` + `eval_path("e8")`) keeps selecting its reader: the narrowing
stays sound.
"""

import importlib
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_select_tests_570 import _tree
from tests.test_select_tests_570_rulings import EXTRA

ROOT = Path(__file__).resolve().parents[2]

TREE = {
    **EXTRA,
    # note 1: the stem equals the folder's name
    "backend/src/mkc/models/__init__.py": "",
    "backend/src/mkc/models/models.yaml": "models: []\n",
    "backend/src/mkc/shelf.py": 'KIND = "models"\n',
    "backend/tests/test_shelf.py": "from mkc.shelf import KIND\n",
    "backend/tests/test_reads_models_yaml.py": 'F = "models.yaml"\n',
    # note 2: a CLI module with option strings
    "backend/src/mkc/cli.py": 'OPTS = ("items", "e4")\n',
    "backend/tests/test_cli_options.py": "import mkc.cli\n",
    "eval/e4/items.yaml": "- id: a\n",
    "backend/tests/test_reads_e4_items.py": 'F = "eval/e4/items.yaml"\n',
    # a real stem-and-folder pair, which must keep working
    "backend/src/mkc/eval/e8_sets.py": 'SET_NAMES = ("injection",)\nPATH = eval_path("e8")\n',
    "backend/tests/eval/test_e8_sets.py": "from mkc.eval import e8_sets\n",
    "eval/e8/injection.yaml": "- id: a\n",
}


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return _tree(tmp_path / "repo", TREE)


@pytest.fixture(scope="module")
def sel() -> ModuleType:
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        return importlib.import_module("select_tests")
    finally:
        sys.path.remove(str(ROOT / "scripts"))


def test_a_stem_equal_to_its_folder_is_no_pair(sel: ModuleType, tree: Path) -> None:
    """`mkc/models/models.yaml` selects the tests that name `models.yaml`, and not the tests
    of a module that only holds the string `"models"` (note 1)."""
    picked = sel.select(["backend/src/mkc/models/models.yaml"], tree)
    assert not picked.full, picked.reason
    assert "tests/test_reads_models_yaml.py" in picked.tests, picked.reason
    assert "tests/test_shelf.py" not in picked.tests, picked.reason


def test_a_cli_option_pair_does_not_widen_a_data_file(sel: ModuleType, tree: Path) -> None:
    """`mkc.cli` holds `"items"` and `"e4"` as option strings; `eval/e4/items.yaml` selects
    the tests that name it, never the tests that import `mkc.cli` (note 2)."""
    picked = sel.select(["eval/e4/items.yaml"], tree)
    assert not picked.full, picked.reason
    assert "tests/test_reads_e4_items.py" in picked.tests, picked.reason
    assert "tests/test_cli_options.py" not in picked.tests, picked.reason


def test_a_real_pair_still_selects_its_reader(sel: ModuleType, tree: Path) -> None:
    """Soundness: `e8_sets.py` holds `"injection"` and `eval_path("e8")`, so
    `eval/e8/injection.yaml` still selects its tests."""
    picked = sel.select(["eval/e8/injection.yaml"], tree)
    assert "tests/eval/test_e8_sets.py" in picked.tests, picked.reason


def test_the_real_models_file_selects_a_narrow_set(sel: ModuleType) -> None:
    """The real `models.yaml` selected 376 modules; the guard drops the tests reached only
    through modules that hold `"models"` as a dictionary key, such as `mkc.decision.thresholds`
    (development agent: 325 at `9578a7d`). Under 100 is out of reach without a new rule: the
    reader `mkc.models.config` alone reaches 274 (tests import `tests.harness.test_loop` and
    `tests.models.test_client` as helpers), and `mkc.models.types` and `mkc.harness.loop` name
    the file in attribute docstrings. So the bound is 350 (the test agent guessed 100)."""
    picked = sel.select(["backend/src/mkc/models/models.yaml"], ROOT)
    assert not picked.full, picked.reason
    assert len(picked.tests) < 350, len(picked.tests)
    assert "tests/decision/test_thresholds.py" not in picked.tests, picked.reason
    assert "tests/extraction/test_mkc28_settings.py" in picked.tests


def test_the_real_e4_items_file_does_not_select_the_cli_tests(sel: ModuleType) -> None:
    """The real `eval/e4/items.yaml` no longer selects `tests/test_cli_release_error_508.py`
    (it imports `mkc.cli` and does not name the file). Development agent: `tests/test_cli.py`
    names `items.yaml` (a file it writes in `tmp_path`), so the text rule keeps it."""
    picked = sel.select(["eval/e4/items.yaml"], ROOT)
    assert not picked.full, picked.reason
    assert picked.tests, picked.reason
    assert "tests/test_cli_release_error_508.py" not in picked.tests, picked.reason


def test_the_docstring_states_the_stem_and_folder_pair_rule(sel: ModuleType) -> None:
    """The module docstring names the pair rule ("apart") and says it does not apply when the
    stem equals the folder's name (note 3)."""
    doc = " ".join((sel.__doc__ or "").split())
    assert "apart" in doc, "the stem-and-folder pair rule is not in the docstring"
    assert re.search(r"stem (equals|matches|is the same as|is) (its |the )?folder", doc), doc
