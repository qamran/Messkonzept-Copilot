"""MKC-570 (lane G, rulings G-570-7 and G-570-8), red tests by the development agent.

Review round 1 (ruling G-570-12): G-570-7's name rule now holds for scripts only; every other
non-Python file selects the full suite (the cases below changed with it).

G-570-7: a changed file the import graph can't see (a script under `scripts/`, a non-Python
file under `backend/`, `backend/Dockerfile`, `compose.yaml`, `deploy/**`, `cd.yml`,
`restore-test.yml`) selects every test module whose text names its file name (the
basename, as a whole name: `cd.yml` is not named by `abcd.yml`); a script is also named by
an import of its stem (tests load scripts through `sys.path`: `import check_tool`, or
`importlib.import_module("check_tool")`), and so is every script that imports it. A helper
under `tests/` that names it selects its importers. When no test names it: the full suite.
`ci.yml` stays a shared file.

G-570-8: a frontend-only change selects no backend tests; `mkc/__init__.py` and a deleted
`mkc` module select the full suite; tier B (the LangGraph tests) runs only when a selected
test is a tier B file or imports `mkc.eval.e4_langgraph*` (`Selection.tier_b`, CLI
`--tier-b` prints `yes` or `no`), and always with the full suite.
"""

import importlib
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_select_tests_570 import SELECTOR, _tree

ROOT = Path(__file__).resolve().parents[2]

EXTRA = {
    "scripts/check_tool.py": "X = 1\n",
    "scripts/uses_tool.py": "import check_tool\n",
    "scripts/check_lonely.py": "Y = 1\n",
    "backend/prompts/infer_lbs.v1.md": "# Prompt\n",
    "backend/data/rules.yaml": "rules: []\n",
    "backend/Dockerfile": "FROM scratch\n",
    "compose.yaml": "services: {}\n",
    "deploy/helm/mkc/values.yaml": "a: 1\n",
    ".github/workflows/cd.yml": "name: cd\n",
    ".github/workflows/restore-test.yml": "name: restore\n",
    "backend/src/mkc/eval/__init__.py": "",
    "backend/src/mkc/eval/e4_langgraph.py": "ARM = 1\n",
    "backend/src/mkc/eval/e4.py": "E4 = 1\n",
    "backend/tests/eval/__init__.py": "",
    "backend/tests/eval/test_e4_langgraph_arm.py": (
        "def test_arm() -> None:\n    from mkc.eval.e4_langgraph import ARM\n\n    assert ARM\n"
    ),
    "backend/tests/eval/test_e4_langgraph_e4.py": "from mkc.eval.e4 import E4\n",
    "backend/tests/eval/test_e4_langgraph_mutation_gaps.py": "Z = 1\n",
    "backend/tests/eval/test_e4_plain.py": "from mkc.eval.e4 import E4\n",
    "backend/tests/eval/test_arm_user.py": "from mkc.eval import e4_langgraph\n",
    "backend/tests/test_names_prompt.py": 'PROMPT = "prompts/infer_lbs.v1.md"\n',
    "backend/tests/test_names_data.py": "# reads backend/data/rules.yaml\n",
    "backend/tests/test_names_docker.py": 'DOCKERFILE = "Dockerfile"\n',
    "backend/tests/test_names_compose.py": "# compose.yaml, the stack\n",
    "backend/tests/test_names_helm.py": "VALUES = 'deploy/helm/mkc/values.yaml'\n",
    "backend/tests/test_names_cd.py": "CD = '.github/workflows/cd.yml'\n",
    "backend/tests/test_names_abcd.py": "OTHER = 'abcd.yml'\n",
    "backend/tests/test_names_ci.py": "CI = 'ci.yml'\n",
    "backend/tests/test_imports_tool.py": "import check_tool\n",
    "backend/tests/test_loads_uses.py": (
        "import importlib\n\nM = importlib.import_module('uses_tool')\n"
    ),
    "backend/tests/restore_helper.py": "WF = 'restore-test.yml'\n",
    "backend/tests/test_restore_user.py": "from tests.restore_helper import WF\n",
}


@pytest.fixture
def sel() -> ModuleType:
    assert SELECTOR.is_file(), "scripts/select_tests.py is missing"
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        return importlib.import_module("select_tests")
    finally:
        sys.path.remove(str(ROOT / "scripts"))


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return _tree(tmp_path / "repo", EXTRA)


def _tests(sel: ModuleType, root: Path, *changed: str) -> list[str]:
    picked = sel.select(list(changed), root)
    assert not picked.full, picked.reason
    return list(picked.tests)


# --- G-570-7: files the import graph can't see -------------------------------------------


# Review round 1 (G-570-12, replaces G-570-7 for every file but a script): a non-Python file
# selects the full suite even when a test names it; a script keeps the name rule.


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        (
            "scripts/check_tool.py",
            ["tests/test_imports_tool.py", "tests/test_loads_uses.py"],
        ),
        ("scripts/uses_tool.py", ["tests/test_loads_uses.py"]),
    ],
)
def test_a_script_selects_the_tests_that_name_or_import_it(
    sel: ModuleType, tree: Path, changed: str, expected: list[str]
) -> None:
    assert _tests(sel, tree, changed) == expected


@pytest.mark.parametrize(
    "changed",
    [
        "scripts/check_lonely.py",
        "backend/prompts/infer_lbs.v1.md",
        "backend/data/rules.yaml",
        "backend/Dockerfile",
        "compose.yaml",
        "deploy/helm/mkc/values.yaml",
        ".github/workflows/cd.yml",
        ".github/workflows/restore-test.yml",
        "deploy/other.yaml",
        "backend/data/unnamed.json",
    ],
)
def test_an_unnamed_script_or_any_non_python_file_selects_the_full_suite(
    sel: ModuleType, tree: Path, changed: str
) -> None:
    (tree / changed).parent.mkdir(parents=True, exist_ok=True)
    if not (tree / changed).exists():
        (tree / changed).write_text("x" + chr(10), encoding="utf-8")
    picked = sel.select([changed], tree)
    # MKC-647: never the full suite (the name rule; an unnamed file selects no tests).
    assert not picked.full, picked.reason


def test_ci_yml_stays_a_shared_file_even_when_a_test_names_it(sel: ModuleType, tree: Path) -> None:
    picked = sel.select([".github/workflows/ci.yml"], tree)
    assert picked.full and ".github/workflows/ci.yml" in picked.reason


# --- G-570-8 -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "changed", [["frontend/src/app.tsx"], ["frontend/package.json", "frontend/README.md"]]
)
def test_a_frontend_only_change_selects_no_backend_tests(
    sel: ModuleType, tree: Path, changed: list[str]
) -> None:
    picked = sel.select(changed, tree)
    assert not picked.full and list(picked.tests) == [], picked.reason


def test_a_frontend_change_beside_a_module_adds_nothing(sel: ModuleType, tree: Path) -> None:
    assert _tests(sel, tree, "frontend/src/app.tsx", "backend/src/mkc/mid.py") == [
        "tests/test_mid.py"
    ]


def test_the_mkc_package_init_selects_the_full_suite(sel: ModuleType, tree: Path) -> None:
    picked = sel.select(["backend/src/mkc/__init__.py"], tree)
    assert picked.full and "backend/src/mkc/__init__.py" in picked.reason


def test_a_deleted_mkc_module_selects_the_full_suite(sel: ModuleType, tree: Path) -> None:
    picked = sel.select(["backend/src/mkc/gone.py"], tree)
    assert picked.full and "backend/src/mkc/gone.py" in picked.reason


@pytest.mark.parametrize(
    ("changed", "tier_b"),
    [
        (["backend/src/mkc/eval/e4_langgraph.py"], True),  # the arm, through a lazy import
        (["backend/tests/eval/test_e4_langgraph_mutation_gaps.py"], True),  # a tier B file
        (["backend/tests/eval/test_arm_user.py"], True),  # imports mkc.eval.e4_langgraph
        (["backend/tests/eval/test_e4_plain.py"], False),
        (["backend/src/mkc/mid.py"], False),
        (["README.md"], False),
        (["backend/pyproject.toml"], True),  # the full suite
    ],
)
def test_tier_b_runs_only_for_a_langgraph_test_or_the_full_suite(
    sel: ModuleType, tree: Path, changed: list[str], tier_b: bool
) -> None:
    assert sel.select(changed, tree).tier_b is tier_b


def test_the_e4_module_selects_a_tier_b_file_without_tier_b_imports(
    sel: ModuleType, tree: Path
) -> None:
    """`mkc.eval.e4` is not `e4_langgraph*`, but its tier B importer is a tier B file."""
    picked = sel.select(["backend/src/mkc/eval/e4.py"], tree)
    assert list(picked.tests) == [
        "tests/eval/test_e4_langgraph_e4.py",
        "tests/eval/test_e4_plain.py",
    ]
    assert picked.tier_b is True


@pytest.mark.parametrize(
    ("changed", "answer"),
    [
        ("backend/src/mkc/eval/e4_langgraph.py", "yes"),
        ("backend/src/mkc/mid.py", "no"),
        ("backend/pyproject.toml", "yes"),
    ],
)
def test_the_cli_answers_tier_b(tree: Path, changed: str, answer: str) -> None:
    done = subprocess.run(
        [sys.executable, "-I", str(SELECTOR), "--root", str(tree), "--tier-b", changed],
        cwd=tree,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"{answer}\n"
    assert "select_tests: " not in done.stderr
