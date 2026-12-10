"""MKC-570 (lane G, rulings G-570-1 and G-570-3), red tests: `scripts/select_tests.py`.

The selector turns a list of changed files (paths from the repo root, as `git diff` prints
them) into the test modules to run. Pinned interface (the lane file repeats it):

- `select_tests.select(changed: list[str], root: Path) -> Selection`; `root` is the repo
  root (it holds `backend/`). `Selection.full` (bool), `Selection.tests` (sorted posix
  paths relative to `backend/`, such as `tests/sub/test_deep.py`; empty when `full`) and
  `Selection.reason` (str; for a full suite it names the file that caused it).
- CLI: `python scripts/select_tests.py [--root ROOT] [--base BASE] [FILE ...]`. With FILEs
  they are the changed list; without, the changed list is `git diff --name-only
  --no-renames BASE...HEAD` plus the working tree and untracked files (BASE defaults to
  `origin/main`). Exit 0. stdout: `ALL` alone for the full suite, else one test path per
  line (nothing for none). stderr: one summary line, `select_tests: full suite: <reason>`
  or `select_tests: selected <n> test modules: <reason>` (n may be 0). A git failure or an
  unreadable base selects the full suite. Standard library only (CI runs it with python3).

Rules (issue #570 scope 1, G-570-3: err toward running more):
- a changed `backend/src/mkc` module selects every test module that imports it, directly or
  through other `mkc` modules (package `__init__` files, relative imports, imports inside a
  function and `importlib.import_module("mkc....")` with a literal count);
- a changed test module selects itself and every test module that imports it; a changed
  test helper (`tests/helpers.py`) selects the tests that import it;
- a shared file selects the full suite: any `conftest.py`, `backend/pyproject.toml`,
  `backend/uv.lock`, `backend/migrations/**`, `mkc/config.py`, `mkc/db/models.py`,
  `scripts/pre_pr.sh`, `scripts/select_tests.py`, `.github/workflows/ci.yml`;
- only `.md` files outside `backend/` select nothing;
- fail closed (G-570-3): an `mkc` import that resolves to no file, or a file that does not
  parse, selects the full suite; so does a file the rules do not place (a non-Python file
  under `backend/`, a script under `scripts/`: tests load scripts through `sys.path`);
- a test module that imports through `importlib.import_module(<not a literal>)` is selected
  for any `mkc` change; a deleted file is never printed.
"""

import ast
import importlib
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
SELECTOR = ROOT / "scripts" / "select_tests.py"

FILES = {
    "README.md": "# Readme\n",
    "docs/plan.md": "# Plan\n",
    "scripts/pre_pr.sh": "#!/usr/bin/env bash\n",
    "scripts/check_x.py": "print('ok')\n",
    ".github/workflows/ci.yml": "name: ci\n",
    "backend/pyproject.toml": "[project]\nname = 'x'\n",
    "backend/uv.lock": "version = 1\n",
    "backend/migrations/versions/0001_init.py": "revision = '0001'\n",
    "backend/prompts/extract.v1.md": "# Prompt\n",
    "backend/src/mkc/__init__.py": "",
    "backend/src/mkc/config.py": "SETTING = 1\n",
    "backend/src/mkc/db/__init__.py": "",
    "backend/src/mkc/db/models.py": "MODEL = 1\n",
    "backend/src/mkc/leaf.py": "x = 1\n",
    "backend/src/mkc/mid.py": "from mkc.leaf import x\n\ny = x\n",
    "backend/src/mkc/other.py": "y = 2\n",
    "backend/src/mkc/base.py": "z = 3\n",
    "backend/src/mkc/pkg/__init__.py": "from mkc.base import z\n",
    "backend/src/mkc/pkg/mod.py": "from . import sib\n",
    "backend/src/mkc/pkg/sib.py": "w = 4\n",
    "backend/src/mkc/lazy.py": "v = 5\n",
    "backend/src/mkc/dyn.py": "u = 6\n",
    "backend/tests/__init__.py": "",
    "backend/tests/conftest.py": "",
    "backend/tests/helpers.py": "from mkc.other import y\n",
    "backend/tests/test_leaf.py": "from mkc.leaf import x\n\nX = x\n",
    "backend/tests/test_mid.py": "import mkc.mid\n",
    "backend/tests/test_other.py": "from mkc.other import y\n",
    "backend/tests/test_helper_user.py": "from tests.helpers import y\n",
    "backend/tests/test_pkg.py": "from mkc.pkg import mod\n",
    "backend/tests/test_lazy.py": (
        "def test_v() -> None:\n    from mkc.lazy import v\n\n    assert v\n"
    ),
    "backend/tests/test_dyn.py": "import importlib\n\nM = importlib.import_module('mkc.dyn')\n",
    "backend/tests/test_reuse.py": "from tests.test_leaf import X\n",
    "backend/tests/test_plain.py": "def test_plain() -> None:\n    assert True\n",
    "backend/tests/sub/__init__.py": "",
    "backend/tests/sub/conftest.py": "",
    "backend/tests/sub/test_deep.py": "from mkc.pkg.sib import w\n",
}


@pytest.fixture
def sel() -> ModuleType:
    assert SELECTOR.is_file(), "scripts/select_tests.py is missing"
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        return importlib.import_module("select_tests")
    finally:
        sys.path.remove(str(ROOT / "scripts"))


def _tree(root: Path, extra: dict[str, str] | None = None) -> Path:
    for rel, text in {**FILES, **(extra or {})}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return _tree(tmp_path / "repo")


def _tests(sel: ModuleType, root: Path, *changed: str) -> list[str]:
    picked = sel.select(list(changed), root)
    assert not picked.full, picked.reason
    return list(picked.tests)


# --- a changed mkc module ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("module", "expected"),
    [
        ("leaf.py", ["tests/test_leaf.py", "tests/test_mid.py", "tests/test_reuse.py"]),
        ("mid.py", ["tests/test_mid.py"]),
        ("other.py", ["tests/test_helper_user.py", "tests/test_other.py"]),
        ("base.py", ["tests/sub/test_deep.py", "tests/test_pkg.py"]),
        ("pkg/__init__.py", ["tests/sub/test_deep.py", "tests/test_pkg.py"]),
        ("pkg/sib.py", ["tests/sub/test_deep.py", "tests/test_pkg.py"]),
        ("pkg/mod.py", ["tests/test_pkg.py"]),
        ("lazy.py", ["tests/test_lazy.py"]),
        ("dyn.py", ["tests/test_dyn.py"]),
    ],
)
def test_a_changed_module_selects_the_tests_that_import_it(
    sel: ModuleType, tree: Path, module: str, expected: list[str]
) -> None:
    assert _tests(sel, tree, f"backend/src/mkc/{module}") == expected


def test_docs_beside_a_module_change_add_nothing(sel: ModuleType, tree: Path) -> None:
    assert _tests(sel, tree, "README.md", "backend/src/mkc/mid.py") == ["tests/test_mid.py"]


# --- a changed test file -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        ("tests/test_other.py", ["tests/test_other.py"]),
        ("tests/test_leaf.py", ["tests/test_leaf.py", "tests/test_reuse.py"]),
        ("tests/helpers.py", ["tests/test_helper_user.py"]),
        ("tests/sub/test_deep.py", ["tests/sub/test_deep.py"]),
        ("tests/test_plain.py", ["tests/test_plain.py"]),
    ],
)
def test_a_changed_test_file_selects_itself_and_its_importers(
    sel: ModuleType, tree: Path, changed: str, expected: list[str]
) -> None:
    assert _tests(sel, tree, f"backend/{changed}") == expected


def test_a_deleted_test_file_is_not_selected(sel: ModuleType, tree: Path) -> None:
    """Review round 1 (ruling G-570-11): a deleted `.py` file selects the full suite (its
    importers can't be read); a deleted file is still never printed."""
    changed = ["backend/tests/test_gone.py", "backend/src/mkc/mid.py"]
    picked = sel.select(changed, tree)
    assert picked.full and list(picked.tests) == [], picked.reason


# --- shared files: the full suite --------------------------------------------------------

SHARED = [
    "backend/tests/conftest.py",
    "backend/tests/sub/conftest.py",
    "backend/pyproject.toml",
    "backend/uv.lock",
    "backend/migrations/versions/0001_init.py",
    "backend/src/mkc/config.py",
    "backend/src/mkc/db/models.py",
    "scripts/pre_pr.sh",
    "scripts/select_tests.py",
    ".github/workflows/ci.yml",
]


@pytest.mark.parametrize("shared", SHARED)
def test_a_shared_file_selects_the_full_suite(sel: ModuleType, tree: Path, shared: str) -> None:
    picked = sel.select(["backend/src/mkc/mid.py", shared], tree)
    assert picked.full, (shared, picked.tests)
    assert list(picked.tests) == []
    assert shared in picked.reason, picked.reason


# --- docs only: none ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "changed", [["README.md"], ["docs/plan.md", "handoff/lane-g.md", "AGENTS.md"], []]
)
def test_docs_only_selects_no_tests(sel: ModuleType, tree: Path, changed: list[str]) -> None:
    picked = sel.select(changed, tree)
    assert not picked.full and list(picked.tests) == [], picked.reason


# --- fail closed (G-570-3) ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("changed", "why"),
    [
        ("backend/prompts/extract.v1.md", "a Markdown prompt under backend/ ships in the image"),
        ("scripts/check_x.py", "tests load scripts through sys.path, not mkc imports"),
    ],
)
def test_a_file_the_rules_do_not_place_selects_the_full_suite(
    sel: ModuleType, tree: Path, changed: str, why: str
) -> None:
    # MKC-647: no test names it, so no tests (not the full suite), and the reason says so.
    picked = sel.select([changed], tree)
    assert not picked.full and list(picked.tests) == [], why
    assert changed in picked.reason, picked.reason


@pytest.mark.parametrize(
    ("extra", "what"),
    [
        ({"backend/tests/test_broken.py": "def oops(:\n"}, "test_broken.py"),
        ({"backend/src/mkc/broken.py": "def oops(:\n"}, "broken.py"),
        ({"backend/tests/test_missing.py": "from mkc.missing import q\n"}, "mkc.missing"),
    ],
)
def test_an_unparsable_file_or_unknown_import_selects_the_full_suite(
    sel: ModuleType, tmp_path: Path, extra: dict[str, str], what: str
) -> None:
    root = _tree(tmp_path / "repo", extra)
    picked = sel.select(["backend/src/mkc/mid.py"], root)
    assert picked.full, picked.tests
    assert what in picked.reason, picked.reason


def test_a_dynamic_import_is_selected_for_any_module_change(
    sel: ModuleType, tmp_path: Path
) -> None:
    dynamic = (
        "import importlib\n\n\n"
        "def load(name: str) -> object:\n    return importlib.import_module(name)\n"
    )
    root = _tree(tmp_path / "repo", {"backend/tests/test_any.py": dynamic})
    assert _tests(sel, root, "backend/src/mkc/mid.py") == ["tests/test_any.py", "tests/test_mid.py"]


# --- the real tree -----------------------------------------------------------------------


def test_a_leaf_module_of_the_real_tree_selects_a_strict_subset(sel: ModuleType) -> None:
    every = sorted(
        p.relative_to(ROOT / "backend").as_posix()
        for p in (ROOT / "backend" / "tests").rglob("test_*.py")
    )
    picked = sel.select(["backend/src/mkc/backup.py"], ROOT)
    assert not picked.full, picked.reason
    tests = list(picked.tests)
    imports = re.compile(r"^\s*(?:from mkc\.backup import|import mkc\.backup)", re.M)
    direct = [
        t for t in every if imports.search((ROOT / "backend" / t).read_text(encoding="utf-8"))
    ]
    assert direct and set(direct) <= set(tests), (direct, tests)
    assert "tests/test_pre_pr.py" not in tests
    assert len(tests) < len(every)


@pytest.mark.parametrize("shared", ["backend/src/mkc/config.py", "backend/src/mkc/db/models.py"])
def test_a_shared_module_of_the_real_tree_selects_the_full_suite(
    sel: ModuleType, shared: str
) -> None:
    assert sel.select([shared], ROOT).full


def test_the_selector_uses_the_standard_library_only() -> None:
    assert SELECTOR.is_file(), "scripts/select_tests.py is missing"
    tree = ast.parse(SELECTOR.read_text(encoding="utf-8"))
    names = {
        a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
    }
    names |= {
        n.module.split(".")[0]
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and n.module and not n.level
    }
    assert names <= set(sys.stdlib_module_names) | {"__future__"}, names - set(
        sys.stdlib_module_names
    )


# --- the CLI -----------------------------------------------------------------------------


def _cli(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    assert SELECTOR.is_file(), "scripts/select_tests.py is missing"
    return subprocess.run(
        [sys.executable, "-I", str(SELECTOR), "--root", str(root), *args],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
    )


@pytest.mark.parametrize(
    ("changed", "stdout", "summary"),
    [
        (
            ["backend/src/mkc/leaf.py"],
            "tests/test_leaf.py\ntests/test_mid.py\ntests/test_reuse.py\n",
            "select_tests: selected 3 test modules: ",
        ),
        (["backend/pyproject.toml"], "ALL\n", "select_tests: full suite: "),
        (["README.md"], "", "select_tests: selected 0 test modules: "),
    ],
)
def test_the_cli_prints_the_tests_and_a_summary(
    tree: Path, changed: list[str], stdout: str, summary: str
) -> None:
    done = _cli(tree, *changed)
    assert done.returncode == 0, done.stderr
    assert done.stdout == stdout
    lines = [line for line in done.stderr.splitlines() if line.startswith("select_tests: ")]
    assert len(lines) == 1 and lines[0].startswith(summary), done.stderr
    if stdout == "ALL\n":
        assert "backend/pyproject.toml" in lines[0]


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def git_tree(tree: Path) -> Path:
    _git(tree, "init", "-q", "-b", "main")
    _git(tree, "config", "user.email", "test@example.com")
    _git(tree, "config", "user.name", "Test")
    _git(tree, "config", "commit.gpgsign", "false")
    _git(tree, "add", ".")
    _git(tree, "commit", "-q", "-m", "base")
    _git(tree, "checkout", "-q", "-b", "mkc-1-x")
    return tree


def test_the_cli_reads_the_branch_diff_from_git(git_tree: Path) -> None:
    (git_tree / "backend/src/mkc/mid.py").write_text(
        "from mkc.leaf import x\n\ny = x + 1\n", encoding="utf-8"
    )
    _git(git_tree, "commit", "-q", "-am", "MKC-1: mid")
    done = _cli(git_tree, "--base", "main")
    assert done.returncode == 0, done.stderr
    assert done.stdout == "tests/test_mid.py\n"


def test_the_cli_adds_the_working_tree_and_untracked_files(git_tree: Path) -> None:
    (git_tree / "backend/src/mkc/mid.py").write_text(
        "from mkc.leaf import x\n\ny = 0\n", encoding="utf-8"
    )
    (git_tree / "backend/tests/test_new.py").write_text(
        "def test_new() -> None:\n    pass\n", encoding="utf-8"
    )
    done = _cli(git_tree, "--base", "main")
    assert done.returncode == 0, done.stderr
    assert done.stdout == "tests/test_mid.py\ntests/test_new.py\n"


def test_an_unreadable_base_selects_the_full_suite(git_tree: Path) -> None:
    done = _cli(git_tree, "--base", "no-such-base")
    assert done.returncode == 0, done.stderr
    assert done.stdout == "ALL\n"
    assert "select_tests: full suite: " in done.stderr
