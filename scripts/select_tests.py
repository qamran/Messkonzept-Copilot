"""Select the backend test modules a change needs (MKC-570, decisions 279 and 280).

CI's `backend` job (on a PR and on a push to `main`) and the local gate
(`scripts/pre_pr.sh`) run only the tests this script selects; `backend-full` runs the whole
suite only when started by hand (MKC-647). Shared and deleted Python files still select the
full suite; a non-Python file never does (MKC-647, the user: no full-suite runs).

Rules, for each changed file (paths from the repo root, as `git diff` prints them):

- Docs: a `.md` file outside `backend/` selects nothing; so does a file under `frontend/`
  (the `frontend` job runs its own tests, G-570-8).
- Shared files select the full suite: any `conftest.py`, `backend/pyproject.toml`,
  `backend/uv.lock`, `backend/migrations/**`, `mkc/__init__.py`, `mkc/config.py`,
  `mkc/db/models.py`, an `__init__.py` under `backend/tests/`, `scripts/pre_pr.sh`, this
  script and `.github/workflows/ci.yml`. So does any deleted `.py` file (a test, a helper,
  a module or a script: its importers can't be read, G-570-11).
- MKC-647: any other non-Python file (a prompt, `models.yaml`, `backend/data/*`, `eval/**`,
  `.gitignore`, `.github/**`, `Dockerfile`, compose, deploy) selects the tests and helpers
  whose text names it, and the tests that import a module naming it in a code string (not
  a docstring; a shared module such as `mkc/config.py` is no namer), directly or through
  test helpers, never through another module or a `conftest.py`. Names: its file name; a
  versioned name without its last extension (`gold_draft.v2`, the loader adds `.md`); a
  file beside it whose name is its prefix (`candidates.yaml` for
  `candidates-openrouter.yaml`, the folder rule); the stem and the folder apart (an `mkc`
  module whose code holds the stem as a whole string and the folder's name as a path part,
  `"injection"` and `eval_path("e8")`: a call named `Path`, `PurePath`, `join`, `joinpath`
  or `...path`, or `/`, also through a module-level constant; not an option or a command
  name such as `mkc.cli`'s `"e4"`, MKC-656), never when the stem equals its folder's name
  (`models/models.yaml`); a module that imports such a pair module directly and holds the
  stem as a whole string in its code (`mkc.eval.e8`, PR #660 review); when none of these
  is named, its stem (`infer_lbs`). Nothing names it: no tests, and the summary line names
  the file. Known limit: a loader that builds the name from other parts.
- A changed `backend/src/mkc` module selects every test module that imports it, directly or
  through other modules (an import of `mkc.a.b` also runs `mkc/a/__init__.py`;
  `from pkg import name` is the submodule when `pkg/name.py` exists; relative imports,
  imports inside a function, `importlib.import_module("mkc....")` with a literal, an
  f-string literal prefix such as `f"mkc.eval.{name}"` (every module under it) and a
  string naming a module, such as a monkeypatch target, count; so does a module-level
  string constant passed by name). Text counts too (G-570-13, as built per G-570-18): a
  test or helper whose text holds `mkc` followed by `.name` or `/name` parts (a dotted name
  or a forward-slash path, in code, strings or subprocess code) depends on the longest
  module those parts name (MODULE_TEXT). A scanner is a test file holding the quoted token
  `"src"` or `'src'` and `.glob(`, `.rglob(` or `walk(` (SCANS_SRC, GLOBS). Scanners, the
  always-list ALWAYS (the repo-wide guards) and a test that calls `import_module` with
  anything else run on every `mkc` change. Accepted known limits (G-570-18): `src` only
  inside a longer path string, `mkc.__file__`, `iterdir(`, `git ls-files`, backslash
  paths, the parent packages of a text dependency, the submodule in a `from mkc.x import y`
  string, computed names.
- A changed test module selects itself and its importers; a changed helper under `tests/`
  selects its importers. A test whose text names another test file by its path (from
  `tests/` or `backend/`, MKC-572.6) depends on it. A deleted file is never printed.
- A `conftest.py` that imports a changed module selects every test under its folder (the
  root one: the full suite).
- A script under `scripts/` selects every module whose text names its file name (the
  basename as a whole name) and their importers; a script is also named by an import of
  its stem (tests load scripts through `sys.path`), also through other scripts. When
  nothing names it: no tests, and the summary line names it (MKC-647).
- A Python file outside `backend/src`, `backend/tests` and `scripts/`: the full suite.
- Fail closed: a `.py` file under `backend/src`, `backend/tests` or `scripts/` that does
  not parse, or an `mkc` or `tests` import that resolves to no file, selects the full suite.

Tier B (the LangGraph arm's tests, G-570-8): `Selection.tier_b` is true for the full suite
and when a selected test is a tier B file or imports `mkc.eval.e4_langgraph*` itself.

Usage: python scripts/select_tests.py [--root ROOT] [--base BASE] [--tier-b] [FILE ...]
  FILEs are the changed list; without them, `git diff --name-only --no-renames
  BASE...HEAD` plus the working tree and untracked files (BASE defaults to origin/main).
  stdout: `ALL` alone for the full suite, else one test path per line (relative to
  `backend/`), nothing for none; with --tier-b, `yes` or `no` instead. stderr: one summary
  line, `select_tests: full suite: <reason>` or `select_tests: selected <n> test modules:
  <reason>` (none with --tier-b). Exit 0; a git failure selects the full suite.
Standard library only (CI runs it with the runner's python3, before `uv sync`).
"""

from __future__ import annotations

import argparse
import ast
import io
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = {
    "backend/pyproject.toml",
    "backend/uv.lock",
    "backend/src/mkc/__init__.py",
    "backend/src/mkc/config.py",
    "backend/src/mkc/db/models.py",
    "scripts/pre_pr.sh",
    "scripts/select_tests.py",
    ".github/workflows/ci.yml",
}
TIER_B = (
    "tests/eval/test_e4_langgraph_arm.py",
    "tests/eval/test_e4_langgraph_e4.py",
    "tests/eval/test_e4_langgraph_mutation_gaps.py",
)
TIER_B_MODULE = "mkc.eval.e4_langgraph"
PACKAGES = ("mkc", "tests")
MODULE_STRING = re.compile(r"^(?:mkc|tests)(?:\.\w+)+$")
# G-570-13, as built per G-570-18: a dotted name or a forward-slash path naming an mkc
# module anywhere in a test's text.
MODULE_TEXT = re.compile(r"(?<![\w.])mkc(?:[./]\w+)+")
# G-570-13, as built per G-570-18: a test holding the quoted token "src" and a glob or walk
# runs on every mkc change; the always-list names the repo-wide guards of AGENTS.md's model
# and safety rules.
SCANS_SRC = re.compile(r"""["']src["']""")
# MKC-572.6: a test file named by its path (from `tests/` or `backend/`), as a test that
# reads another test's text names it; the reader depends on it.
TEST_PATH = re.compile(r"(?<![\w./])(?:tests/)?((?:\w+/)*test_\w+)\.py\b")
GLOBS = re.compile(r"\.r?glob\(|\bos\.walk\(|\bwalk\(")
ALWAYS = (
    "backend/tests/models/test_guards.py",
    "backend/tests/decision/test_guards.py",
    "backend/tests/harness/test_state_guard.py",
)


@dataclass(frozen=True)
class Selection:
    full: bool
    tests: tuple[str, ...]
    reason: str
    tier_b: bool = False


class FailClosed(Exception):
    """The graph can't be trusted: the full suite."""


def _full(reason: str) -> Selection:
    return Selection(True, (), reason, True)


def _shared(path: str) -> bool:
    return (
        path in SHARED
        or path.rsplit("/", 1)[-1] == "conftest.py"
        or path.startswith("backend/migrations/")
        or (path.startswith("backend/tests/") and path.endswith("/__init__.py"))
    )


@dataclass
class Graph:
    """Modules (`mkc.x`, `tests.x`) and scripts (`script:x`), their files, texts and imports."""

    root: Path
    files: dict[str, str] = field(default_factory=dict)  # node -> path from the repo root
    texts: dict[str, str] = field(default_factory=dict)
    deps: dict[str, set[str]] = field(default_factory=dict)
    dynamic: set[str] = field(default_factory=set)
    scanners: set[str] = field(default_factory=set)

    @classmethod
    def build(cls, root: Path) -> Graph:
        graph = cls(root)
        backend = root / "backend"
        sources = [(backend / "src", ""), (backend / "tests", "tests")]
        for base, top in sources:
            for path in sorted(base.rglob("*.py")) if base.is_dir() else []:
                if "__pycache__" in path.parts:
                    continue
                parts = list(path.relative_to(base).with_suffix("").parts)
                if parts[-1] == "__init__":
                    parts.pop()
                graph._add(".".join([top, *parts] if top else parts), path)
        for path in sorted((root / "scripts").glob("*.py")):
            graph._add(f"script:{path.stem}", path)
        for node in list(graph.files):
            graph.deps[node] = graph._imports(node)
            if node.startswith("tests"):
                graph.deps[node] |= graph._text_dependencies(node)
                graph.deps[node] |= graph._test_path_dependencies(node)
                text = graph.texts[node]
                scans = SCANS_SRC.search(text) and GLOBS.search(text)
                if scans or graph.files[node] in ALWAYS:
                    graph.scanners.add(node)
        return graph

    def _text_dependencies(self, node: str) -> set[str]:
        """The mkc modules a test's text names, by dotted name or forward-slash path
        (G-570-13, as built per G-570-18)."""
        found: set[str] = set()
        for match in MODULE_TEXT.finditer(self.texts[node]):
            name = match.group(0).replace("/", ".")
            found |= self._longest_module(name.removesuffix(".py"))
        found.discard(node)
        return found

    def _test_path_dependencies(self, node: str) -> set[str]:
        """The test files a test's text names by path (MKC-572.6)."""
        text = self.texts[node]
        found = {f"tests.{m.group(1).replace('/', '.')}" for m in TEST_PATH.finditer(text)}
        found = {name for name in found if name in self.files}
        found.discard(node)
        return found

    def _add(self, node: str, path: Path) -> None:
        rel = path.relative_to(self.root).as_posix()
        try:
            self.texts[node] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as err:
            raise FailClosed(f"{rel} can't be read ({type(err).__name__})") from err
        self.files[node] = rel

    def _is_package_dir(self, name: str) -> bool:
        parts = name.split(".")
        base = self.root / "backend" / ("tests" if parts[0] == "tests" else "src")
        rest = parts[1:] if parts[0] == "tests" else parts
        return (base.joinpath(*rest)).is_dir()

    def _imports(self, node: str) -> set[str]:
        rel = self.files[node]
        try:
            tree = ast.parse(self.texts[node], filename=rel)
        except (SyntaxError, ValueError) as err:
            raise FailClosed(f"{rel} does not parse ({type(err).__name__})") from err
        found: set[str] = set()
        package = self._package(node)
        constants = {  # `NAME = "text"` at the top: `import_module(NAME)` reads as a literal
            item.targets[0].id: item.value
            for item in tree.body
            if isinstance(item, ast.Assign)
            and len(item.targets) == 1
            and isinstance(item.targets[0], ast.Name)
            and isinstance(item.value, ast.Constant)
            and isinstance(item.value.value, str)
        }
        for item in ast.walk(tree):
            if isinstance(item, ast.Import):
                for alias in item.names:
                    found |= self._absolute(alias.name, rel)
            elif isinstance(item, ast.ImportFrom):
                base = item.module or ""
                if item.level:
                    if package is None:
                        raise FailClosed(f"{rel} has a relative import outside a package")
                    up = package.split(".")
                    keep = len(up) - (item.level - 1)
                    if keep < 1:
                        raise FailClosed(f"{rel} has a relative import above its package")
                    base = ".".join(up[:keep] + ([base] if base else []))
                found |= self._absolute(base, rel)
                for alias in item.names:
                    if f"{base}.{alias.name}" in self.files:
                        found.add(f"{base}.{alias.name}")
            elif isinstance(item, ast.Call) and _is_import_module(item.func) and item.args:
                arg = item.args[0]
                if isinstance(arg, ast.Name) and arg.id in constants:
                    arg = constants[arg.id]
                found |= self._import_module_call(node, arg, rel)
            elif (
                isinstance(item, ast.Constant)
                and isinstance(item.value, str)
                and MODULE_STRING.match(item.value)
            ):
                found |= self._longest_module(item.value)
        found.discard(node)
        return found

    def _package(self, node: str) -> str | None:
        if node.startswith("script:"):
            return None
        if self.files[node].endswith("/__init__.py"):
            return node
        return node.rsplit(".", 1)[0] if "." in node else None

    def _absolute(self, name: str, rel: str) -> set[str]:
        """The nodes an import of `name` runs; an unknown `mkc` or `tests` name fails closed."""
        parts = name.split(".")
        if parts[0] not in PACKAGES:
            script = f"script:{parts[0]}"
            return {script} if script in self.files else set()
        if name not in self.files and not self._is_package_dir(name):
            raise FailClosed(f"{rel} imports {name}, which resolves to no file")
        return {p for i in range(1, len(parts) + 1) if (p := ".".join(parts[:i])) in self.files}

    def _import_module_call(self, node: str, arg: ast.expr, rel: str) -> set[str]:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            if arg.value.startswith("."):
                self.dynamic.add(node)
                return set()
            return self._absolute(arg.value, rel)
        if isinstance(arg, ast.JoinedStr) and arg.values:
            first = arg.values[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                prefix = first.value
                if prefix.split(".")[0] in PACKAGES and prefix.endswith("."):
                    return {n for n in self.files if n.startswith(prefix)}
        self.dynamic.add(node)
        return set()

    def _longest_module(self, name: str) -> set[str]:
        parts = name.split(".")
        for i in range(len(parts), 0, -1):
            if (prefix := ".".join(parts[:i])) in self.files:
                return {prefix}
        return set()

    def naming(self, basename: str) -> set[str]:
        """The nodes whose text names `basename` as a whole name (`cd.yml`, not `abcd.yml`)."""
        pattern = re.compile(rf"(?<![\w-]){re.escape(basename)}(?![\w-])")
        return {node for node, text in self.texts.items() if pattern.search(text)}

    def near(self, starts: set[str]) -> set[str]:
        """MKC-647: the tests among `starts`, and the tests that import a module of `starts`
        directly or through test helpers (never through another `mkc` module, never a
        `conftest.py`)."""
        users: dict[str, set[str]] = {}
        for node, deps in self.deps.items():
            for dep in deps:
                if node.startswith("tests") and not node.endswith("conftest"):
                    users.setdefault(dep, set()).add(node)
        seen = {n for n in starts if n.startswith("tests") and not n.endswith("conftest")}
        todo = list(starts)
        while todo:
            for user in users.get(todo.pop(), ()):
                if user not in seen:
                    seen.add(user)
                    todo.append(user)
        return seen

    def naming_code(self, name: str) -> set[str]:
        """MKC-647: `naming`, but an `mkc` module counts only when a string in its code
        (not a docstring or a comment) names `name`."""
        pattern = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
        found: set[str] = set()
        for node in self.naming(name):
            if not node.startswith("mkc"):
                found.add(node)
                continue
            if _shared(self.files[node]):  # its settings describe every file: no namer
                continue
            if any(pattern.search(s) for s in self.code_strings(node)):
                found.add(node)
        return found

    def code_strings(self, node: str) -> list[str]:
        """MKC-647: the string constants in a module's code, not its docstrings."""
        tree = ast.parse(self.texts[node])
        docs = {
            id(body[0].value)
            for body in (
                [tree.body]
                + [
                    n.body
                    for n in ast.walk(tree)
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                ]
            )
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
        }
        return [
            n.value
            for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
        ]

    def path_strings(self, node: str) -> set[str]:
        """MKC-656: the strings a module's code uses as a path part: an argument of a call
        named `Path`, `PurePath`, `joinpath`, `join` or `...path` (`eval_path("e8")`), or an
        operand of `/` (`root / "data"`), also through a module-level string constant
        (`root / SUITE`). Not an option, a command name or a dictionary value (`mkc.cli`:
        `command("e4")`)."""
        tree = ast.parse(self.texts[node])
        constants = {
            item.targets[0].id: item.value.value
            for item in tree.body
            if isinstance(item, ast.Assign)
            and len(item.targets) == 1
            and isinstance(item.targets[0], ast.Name)
            and isinstance(item.value, ast.Constant)
            and isinstance(item.value.value, str)
        }
        parts: list[ast.expr] = []
        for item in ast.walk(tree):
            if isinstance(item, ast.BinOp) and isinstance(item.op, ast.Div):
                parts += [item.left, item.right]
            elif isinstance(item, ast.Call):
                func = item.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if name in ("Path", "PurePath", "join", "joinpath") or name.endswith("path"):
                    parts += item.args
        found: set[str] = set()
        for part in parts:
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                found.add(part.value)
            elif isinstance(part, ast.Name) and part.id in constants:
                found.add(constants[part.id])
        return found

    def naming_apart(self, stem: str, folder: str) -> set[str]:
        """MKC-647 (PR #648 review 2): the `mkc` modules (not shared) whose code holds the
        file's stem as a whole string and its folder's name as a path part (`"injection"` in
        `SET_NAMES` and `eval_path("e8")`): the loader joins them. MKC-656: no pair when the
        stem equals the folder's name (`models/models.yaml`: one string would be both)."""
        found: set[str] = set()
        if stem == folder:
            return found
        for node in self.naming(stem) & self.naming(folder):
            if (
                node.startswith("mkc")
                and not _shared(self.files[node])
                and stem in self.code_strings(node)
                and folder in self.path_strings(node)
            ):
                found.add(node)
        return found

    def pair_users(self, stem: str, pairs: set[str]) -> set[str]:
        """MKC-656 (PR #660 review 1.1): the `mkc` modules (not shared) that import a pair
        module directly and hold the file's stem as a whole string in their code
        (`mkc.eval.e8` imports `mkc.eval.e8_sets` and branches on `"injection"`): they pick
        the file by its stem through the pair's loader."""
        return {
            node
            for node in self.naming(stem)
            if node.startswith("mkc")
            and not _shared(self.files[node])
            and self.deps.get(node, set()) & pairs
            and stem in self.code_strings(node)
        }

    def closure(self, starts: set[str]) -> set[str]:
        """`starts` and every node that imports one of them, directly or through others."""
        users: dict[str, set[str]] = {}
        for node, deps in self.deps.items():
            for dep in deps:
                users.setdefault(dep, set()).add(node)
        seen = set(starts)
        todo = list(starts)
        while todo:
            for user in users.get(todo.pop(), ()):
                if user not in seen:
                    seen.add(user)
                    todo.append(user)
        return seen


def _is_import_module(func: ast.expr) -> bool:
    if isinstance(func, ast.Attribute):
        return func.attr == "import_module"
    return isinstance(func, ast.Name) and func.id == "import_module"


def _is_test(rel: str) -> bool:
    return rel.startswith("backend/tests/") and rel.rsplit("/", 1)[-1].startswith("test_")


def _node_of(graph: Graph, rel: str) -> str:
    return next(node for node, path in graph.files.items() if path == rel)


def select(changed: list[str], root: Path) -> Selection:
    root = Path(root)
    paths = sorted({p.strip().replace("\\", "/") for p in changed if p.strip()})
    code: list[str] = []
    other: list[str] = []
    data: list[str] = []
    skipped = 0
    for path in paths:
        docs = path.endswith(".md") and not path.startswith("backend/")
        if docs or path.startswith("frontend/"):
            skipped += 1
            continue
        if _shared(path):
            return _full(f"{path} is a shared file")
        if not path.endswith(".py"):  # MKC-647: the name rule, also when deleted
            data.append(path)
            continue
        if not (root / path).is_file():  # G-570-11: its importers can't be read
            return _full(f"{path} was deleted")
        if path.startswith("scripts/") and "/" not in path[len("scripts/") :]:
            other.append(path)
        elif path.startswith(("backend/src/", "backend/tests/")):
            code.append(path)
        else:
            return _full(f"{path} is a Python file outside the import graph")
    if not code and not other and not data:
        what = "docs or frontend only" if skipped else "no changed files"
        return Selection(False, (), f"{what} ({len(paths)} changed files)")
    try:
        graph = Graph.build(root)
    except FailClosed as err:
        return _full(str(err))
    starts = {_node_of(graph, path) for path in code}
    unnamed: list[str] = []
    by_data: set[str] = set()  # MKC-647: named by a non-Python file
    for path in [*other, *data]:
        own = {node for node, rel in graph.files.items() if rel == path}
        base = path.rsplit("/", 1)[-1]
        names = graph.naming_code if path in data else graph.naming
        named = names(base) - own
        stem = base.split(".", 1)[0]
        if path in data:
            # PR #648 review: the name without its last extension (`gold_draft.v2`, a loader
            # adds `.md`) and the folder rule (a module naming a file beside it, such as
            # `candidates.yaml` beside `candidates-openrouter.yaml`) count too.
            short = base.rsplit(".", 1)[0]
            if "." in short:  # a versioned name only: `models` alone names too much
                named |= names(short) - own
            folder = (root / path).parent
            if path.count("/") and stem:  # PR #648 review 2: the stem and the folder apart
                pairs = graph.naming_apart(stem, folder.name) - own
                named |= pairs | (graph.pair_users(stem, pairs) - own)  # PR #660 review 1.1
            if path.count("/") and folder.is_dir():
                for sibling in sorted(folder.iterdir()):
                    family = sibling.name.split(".", 1)[0]  # `candidates` of `candidates.yaml`
                    if (
                        sibling.is_file()
                        and sibling.name != base
                        and len(family) >= 3
                        and base.startswith(family + "-")
                    ):
                        named |= names(sibling.name) - own
        if not named and path in data and stem and stem != base:  # `infer_lbs` for `.v1.md`
            named = names(stem) - own
        if own and len(graph.closure(own)) > 1:  # a script imported by another file
            named |= own
        if not named:  # MKC-647: no tests, and the summary line names the file
            unnamed.append(path)
        if path in data:
            by_data |= named
        else:
            starts |= named
    from_code = graph.closure(starts)
    affected = graph.closure(starts) | graph.near(by_data)
    every = graph.dynamic | graph.scanners  # G-570-13: these run on every mkc change
    if every and any(n.startswith("mkc") for n in affected):
        affected = graph.closure(starts | every) | graph.near(by_data)
        if any(n.startswith("mkc") for n in from_code):
            from_code = graph.closure(starts | every)
    tests: set[str] = set()
    for node in affected:
        rel = graph.files[node]
        if rel == "backend/tests/conftest.py":
            if node not in from_code:  # MKC-647: a data file reached it, no full suite
                continue
            return _full(f"{rel} imports a changed file")
        if rel.endswith("/conftest.py"):
            folder = rel.rsplit("/", 1)[0] + "/"
            tests |= {p for p in graph.files.values() if p.startswith(folder) and _is_test(p)}
        elif _is_test(rel):
            tests.add(rel)
    selected = tuple(sorted(p.removeprefix("backend/") for p in tests))
    arm = {n for n in graph.files if n.startswith(TIER_B_MODULE)}
    tier_b = any(
        path in TIER_B or graph.deps[_node_of(graph, f"backend/{path}")] & arm for path in selected
    )
    reason = (
        f"{len(code)} changed Python files, {len(other)} changed scripts, "
        f"{len(data)} other files, {skipped} docs or frontend files"
    )
    if unnamed:
        reason += f"; {', '.join(unnamed)}: no test or module names it"
    return Selection(False, selected, reason, tier_b)


def _git(root: Path, *args: str) -> list[str]:
    done = subprocess.run(
        ["git", "-c", "core.quotepath=off", *args],
        cwd=root,
        capture_output=True,
        check=True,
    )
    return [p for p in done.stdout.decode("utf-8", errors="replace").split("\0") if p]


def changed_files(root: Path, base: str) -> list[str]:
    """The branch's changes against BASE, then the working tree and untracked files."""
    return [
        *_git(root, "diff", "-z", "--name-only", "--no-renames", f"{base}...HEAD"),
        *_git(root, "diff", "-z", "--name-only", "--no-renames", "HEAD"),
        *_git(root, "ls-files", "-z", "--others", "--exclude-standard"),
    ]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--tier-b", action="store_true")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(newline="\n")  # no CR on Windows: bash reads the lines
    if args.files:
        picked = select(args.files, args.root)
    else:
        try:
            picked = select(changed_files(args.root, args.base), args.root)
        except (OSError, subprocess.CalledProcessError):
            picked = _full(f"git could not list the changes against {args.base}")
    if args.tier_b:
        print("yes" if picked.tier_b else "no")
        return 0
    reason = picked.reason.replace('"', "'").replace("\\", "/")
    if picked.full:
        print("ALL")
        print(f"select_tests: full suite: {reason}", file=sys.stderr)
    else:
        for test in picked.tests:
            print(test)
        print(f"select_tests: selected {len(picked.tests)} test modules: {reason}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
