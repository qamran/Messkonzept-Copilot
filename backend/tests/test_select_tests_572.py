"""MKC-572.6 (#592; the PR #582 round 2 review), red tests: a test that reads another test file
by path depends on it.

`tests/test_cli_output_helper.py` reads `eval/test_e4_cli.py` and `eval/test_e7_cli.py` by
path (relative to `tests/`), so a change to either must select it. The same holds for a path
written from the backend folder (`tests/eval/test_e4_cli.py`).
"""

import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
HELPER = "tests/test_cli_output_helper.py"


@pytest.fixture
def sel() -> ModuleType:
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        return importlib.import_module("select_tests")
    finally:
        sys.path.remove(str(ROOT / "scripts"))


@pytest.mark.parametrize("changed", ["test_e4_cli.py", "test_e7_cli.py"])
def test_a_test_read_by_path_selects_its_reader(sel: ModuleType, changed: str) -> None:
    selection = sel.select([f"backend/tests/eval/{changed}"], ROOT)
    assert not selection.full, selection.reason
    assert HELPER in selection.tests, selection.tests


def test_a_backend_relative_path_counts_too(sel: ModuleType, tmp_path: Path) -> None:
    graph_root = tmp_path / "repo"
    tests = graph_root / "backend" / "tests"
    (graph_root / "backend" / "src" / "mkc").mkdir(parents=True)
    (graph_root / "backend" / "src" / "mkc" / "__init__.py").write_text("", encoding="utf-8")
    (graph_root / "scripts").mkdir()
    (tests / "eval").mkdir(parents=True)
    (tests / "__init__.py").write_text("", encoding="utf-8")
    (tests / "eval" / "__init__.py").write_text("", encoding="utf-8")
    (tests / "eval" / "test_target.py").write_text(
        "def test_x() -> None:\n    pass\n", encoding="utf-8"
    )
    (tests / "test_reader.py").write_text(
        'from pathlib import Path\n\nTEXT = Path("tests/eval/test_target.py")\n\n\n'
        "def test_y() -> None:\n    pass\n",
        encoding="utf-8",
    )
    selection = sel.select(["backend/tests/eval/test_target.py"], graph_root)
    assert not selection.full, selection.reason
    assert "tests/test_reader.py" in selection.tests, selection.tests


def test_a_test_does_not_depend_on_itself_by_its_own_name(sel: ModuleType) -> None:
    selection = sel.select([f"backend/{HELPER}"], ROOT)
    assert selection.tests.count(HELPER) == 1, selection.tests
