"""MKC-656, PR #660 review finding 1.1: a module that imports a stem-and-folder pair (the
loader) and holds the file's stem in its code also names the file.

`mkc.eval.e8_sets` holds `"injection"` and `eval_path("e8")`, the pair. `mkc.eval.e8` imports
it and branches on `"injection"`, `"scope"` and `"triage"`; `tests/eval/test_e8_cli.py`
imports `mkc.eval.e8` (not `e8_sets`) and runs the committed sets. Before MKC-656,
`mkc.eval.e8` was a pair itself (`"suite": "e8"`); the path-part rule dropped it, and with it
the CLI test that fails on a broken set file. These tests keep that reader selected without
undoing the precision the path-part rule gained.
"""

import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_select_tests_570 import _tree
from tests.test_select_tests_570_rulings import EXTRA

ROOT = Path(__file__).resolve().parents[2]

TREE = {
    **EXTRA,
    # the pair: the stem as a string, the folder as a path part
    "backend/src/mkc/eval/e8_sets.py": 'SET_NAMES = ("injection",)\nPATH = eval_path("e8")\n',
    # the loader's user: imports the pair, holds the stem in code, the folder only as a value
    "backend/src/mkc/eval/e8.py": (
        "from mkc.eval.e8_sets import SET_NAMES\n"
        'def kind(name):\n    return 1 if name == "injection" else 2\n'
        'REPORT = {"suite": "e8"}\n'
    ),
    "backend/tests/eval/test_e8_cli.py": "from mkc.eval.e8 import kind\n",
    # imports the pair but never holds the stem: no namer
    "backend/src/mkc/eval/other.py": "from mkc.eval.e8_sets import SET_NAMES\n",
    "backend/tests/eval/test_other.py": "from mkc.eval.other import SET_NAMES\n",
    # holds the stem but imports no pair: no namer
    "backend/src/mkc/eval/lone.py": 'KIND = "injection"\n',
    "backend/tests/eval/test_lone.py": "from mkc.eval.lone import KIND\n",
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


def test_a_user_of_the_pair_that_holds_the_stem_names_the_file(sel: ModuleType, tree: Path) -> None:
    picked = sel.select(["eval/e8/injection.yaml"], tree)
    assert not picked.full, picked.reason
    assert "tests/eval/test_e8_cli.py" in picked.tests, picked.reason


def test_a_user_without_the_stem_or_without_the_pair_names_nothing(
    sel: ModuleType, tree: Path
) -> None:
    picked = sel.select(["eval/e8/injection.yaml"], tree)
    assert "tests/eval/test_other.py" not in picked.tests, picked.reason
    assert "tests/eval/test_lone.py" not in picked.tests, picked.reason


@pytest.mark.parametrize("name", ["injection", "scope", "triage"])
def test_the_real_e8_sets_select_the_cli_test(sel: ModuleType, name: str) -> None:
    """Finding 1.1: the CLI test runs the committed sets and fails on a broken one."""
    picked = sel.select([f"eval/e8/{name}.yaml"], ROOT)
    assert not picked.full, picked.reason
    assert "tests/eval/test_e8_cli.py" in picked.tests, picked.reason
