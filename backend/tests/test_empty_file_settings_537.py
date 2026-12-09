"""MKC-537 (red acceptance tests, lane A, wave 16; rulings A-16-1 and A-16-2).

The image sets `MKC_<X>_FILE` / `MKC_PROMPTS_DIR` with `ENV` (backend/Dockerfile). Compose's
`env_file` (`backend/.env`) and the pods' `envFrom` (the secret) can hand the container the
same name with an empty value, as a `.env` copied from `.env.example` does. The empty value
replaces the image's `ENV`, so nothing in the process remembers the image's path; today the
resolver then falls back to the repo default, which in the image points into the venv,
where nothing is (PR #530 review comment 7466822464, note 1).

The image layout is simulated without Docker: `src/mkc` is copied to
`<tmp>/.venv/lib/python3.12/site-packages/mkc`, so every `parents[3] / "data"` default points
to `<tmp>/.venv/lib/python3.12/data`, where nothing is, as in the image. A child Python imports that
copy first (`PYTHONPATH`) with the variable set to the empty string, and the test checks
that the reader uses the image's path (the Dockerfile's `ENV` value). It asserts the
outcome, not the mechanism: the resolver or a settings validator may decide it (A-16-1),
in one place. One exception: `test_each_setting_is_read_in_one_place` pins the resolver
option (one reader of each field); if the development agent picks the settings validator,
that test changes, with the reason in the PR body.

Red now: every "empty value in the image layout" case and the one-place scan.
Guards (green now): a non-empty value still wins; in the repo an empty value still gives
the repo file; the Dockerfile still sets exactly these six names.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SRC = BACKEND / "src" / "mkc"
DOCKERFILE = BACKEND / "Dockerfile"
ENV_EXAMPLE = ROOT / ".env.example"

# The image's paths, from the Dockerfile's own `ENV` lines.
IMAGE_PATHS: dict[str, str] = dict(
    re.findall(r"^ENV (MKC_\w+_(?:FILE|DIR))=(\S+)$", DOCKERFILE.read_text(encoding="utf-8"), re.M)
)
SETTINGS = (
    "MKC_OPERATORS_FILE",
    "MKC_PROMPTS_DIR",
    "MKC_GOLD_SPLIT_FILE",
    "MKC_RULES_FILE",
    "MKC_LBS_FILE",
    "MKC_DECISION_BANDS_FILE",
    "MKC_EVAL_DIR",  # MKC-626: the eval folder ships in the image too
)

# (setting, import line binding `f`, how the path shows):
# "call": `f()` returns the path; "read": `f()` reads the file; "read-dir": `f()` reads a file
# in the folder.
RESOLVERS = [
    ("MKC_LBS_FILE", "from mkc.reference.lbs import lbs_path as f"),
    ("MKC_OPERATORS_FILE", "from mkc.extraction.operators import operators_path as f"),
    ("MKC_RULES_FILE", "from mkc.advisor.rules import rules_path as f"),
    ("MKC_GOLD_SPLIT_FILE", "from mkc.gold.split import split_path as f"),
    ("MKC_PROMPTS_DIR", "from mkc.extraction.diagram import prompts_dir as f"),
]
READERS = [
    ("MKC_LBS_FILE", "from mkc.reference.lbs import load_lbs as f", "read"),
    ("MKC_OPERATORS_FILE", "from mkc.extraction.operators import load_operators as f", "read"),
    ("MKC_GOLD_SPLIT_FILE", "from mkc.gold.split import load_split as f", "read"),
    (
        "MKC_DECISION_BANDS_FILE",
        "from mkc.decision.thresholds import load_bands\nf = lambda: load_bands('m')",
        "read",
    ),
    ("MKC_PROMPTS_DIR", "from mkc.extraction.diagram import load_prompt as f", "read-dir"),
    ("MKC_PROMPTS_DIR", "from mkc.eval.e3_judge import load_prompt as f", "read-dir"),
    ("MKC_PROMPTS_DIR", "from mkc.rag.answer import load_prompt as f", "read-dir"),
]


def script(binding: str, mode: str) -> str:
    """A child script: bind `f`, then print the path it resolves (`call`) or the files it
    tries to read (`read`, `read-dir`; every read is refused after it is recorded)."""
    return "\n".join(
        [
            "import json, pathlib, mkc",
            binding,
            "seen = []",
            "def spy(self, *args, **kwargs):",
            "    seen.append(self.as_posix())",
            "    raise FileNotFoundError(str(self))",
            f"if {mode != 'call'!r}:",
            "    pathlib.Path.read_text = spy",
            "    pathlib.Path.read_bytes = spy",
            "    pathlib.Path.open = spy",
            "path = None",
            "try:",
            "    result = f()",
            "    if isinstance(result, pathlib.PurePath):",
            "        path = result.as_posix()",
            "except Exception:",
            "    pass",
            "print(json.dumps({'mkc': mkc.__file__, 'path': path, 'seen': seen}))",
        ]
    )


@pytest.fixture(scope="module")
def image_site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`src/mkc` copied into a venv-like folder, where the repo defaults point to nothing."""
    site = tmp_path_factory.mktemp("image") / ".venv" / "lib" / "python3.12" / "site-packages"
    shutil.copytree(SRC, site / "mkc", ignore=shutil.ignore_patterns("__pycache__"))
    assert not (site.parent / "data").exists()
    return site


def run_in(site: Path, binding: str, mode: str, env: dict[str, str]) -> dict[str, Any]:
    child = {k: v for k, v in os.environ.items() if not k.startswith("MKC_")}
    child.update(env, PYTHONPATH=str(site), PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run(
        [sys.executable, "-c", script(binding, mode)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        env=child,
        cwd=site,
    )
    assert done.returncode == 0, done.stderr
    data: dict[str, Any] = json.loads(done.stdout.strip().splitlines()[-1])
    assert Path(str(data["mkc"])).resolve().is_relative_to(site.resolve()), data["mkc"]
    return data


# --- the image's paths ----------------------------------------------------------------------


def test_the_dockerfile_sets_these_paths() -> None:
    """Guard: the list the tests cover is the image's list."""
    assert set(IMAGE_PATHS) == set(SETTINGS), IMAGE_PATHS


# --- an empty value in the image layout (red) -----------------------------------------------


@pytest.mark.parametrize(("name", "binding"), RESOLVERS, ids=[r[1].split()[-3] for r in RESOLVERS])
def test_an_empty_value_in_the_image_gives_the_image_path(
    image_site: Path, name: str, binding: str
) -> None:
    data = run_in(image_site, binding, "call", {name: ""})
    assert data["path"] == IMAGE_PATHS[name], f"{name}='' resolved to {data['path']}"


@pytest.mark.parametrize(
    ("name", "binding", "mode"), READERS, ids=[f"{r[1].split()[1]}" for r in READERS]
)
def test_an_empty_value_in_the_image_makes_the_reader_read_the_image_path(
    image_site: Path, name: str, binding: str, mode: str
) -> None:
    data = run_in(image_site, binding, mode, {name: ""})
    seen = [PurePosixPath(str(p)) for p in data["seen"]]
    if mode == "read-dir":  # a prompt file in the folder
        seen = [p.parent for p in seen if p.suffix == ".md"]
    else:  # the file itself, not a package's metadata read on the way
        seen = [p for p in seen if p.name == PurePosixPath(IMAGE_PATHS[name]).name]
    assert seen, f"the reader read nothing ({name}='')"
    assert str(seen[0]) == IMAGE_PATHS[name], f"{name}='': the reader read {seen}"


def test_an_unset_value_in_the_image_gives_the_image_path_too(image_site: Path) -> None:
    """The empty value means "unset": unset in the image layout lands on the image path."""
    data = run_in(image_site, RESOLVERS[0][1], "call", {})
    assert data["path"] == IMAGE_PATHS["MKC_LBS_FILE"], data["path"]


# --- guards (green now) ---------------------------------------------------------------------


@pytest.mark.parametrize(("name", "binding"), RESOLVERS, ids=[r[1].split()[-3] for r in RESOLVERS])
def test_a_set_value_still_wins_in_the_image(image_site: Path, name: str, binding: str) -> None:
    named = "/elsewhere/" + PurePosixPath(IMAGE_PATHS[name]).name
    data = run_in(image_site, binding, "call", {name: named})
    assert data["path"] == named, data["path"]


@pytest.mark.parametrize(("name", "binding"), RESOLVERS, ids=[r[1].split()[-3] for r in RESOLVERS])
def test_an_empty_value_in_the_repo_still_gives_the_repo_file(
    monkeypatch: pytest.MonkeyPatch, name: str, binding: str
) -> None:
    monkeypatch.setenv(name, "")
    scope: dict[str, object] = {}
    exec(binding, scope)  # one of the import lines above
    path = Path(scope["f"]())  # type: ignore[operator]
    assert path.exists(), f"{name}='' in the repo: {path} is not there"
    assert path.resolve().is_relative_to(BACKEND), path


# --- decided in one place (A-16-1; red) -----------------------------------------------------


def test_each_setting_is_read_in_one_place() -> None:
    """Each of the six fields is read (`<settings>.<field>`) at one place in `src/mkc`
    outside `config.py`, so every reader takes the same decision on an empty value
    (today `prompts_dir` is read in three modules and `decision_bands_file` in two, one of
    them the `--pin` path of `mkc eval e8`). A call of a function with the field's name
    (`diagram.prompts_dir()`) is not a read."""
    fields = {name.removeprefix("MKC_").lower() for name in SETTINGS}
    reads: dict[str, list[str]] = {field: [] for field in fields}
    for path in sorted(SRC.rglob("*.py")):
        if path == SRC / "config.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in fields and id(node) not in called:
                reads[node.attr].append(f"{path.relative_to(SRC).as_posix()}:{node.lineno}")
    many = {field: where for field, where in reads.items() if len(where) != 1}
    assert not many, f"read at more or fewer than one place: {many}"


# --- .env.example (A-16-2; red) -------------------------------------------------------------


def _env_lines() -> list[str]:
    return ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize("name", SETTINGS)
def test_env_example_assigns_no_image_path_setting(name: str) -> None:
    """A `.env` copied from `.env.example` hands the container only a harmless empty value.

    Changed by the development agent (ruling A-16-5, which changes A-16-2): the `NAME=`
    lines stay, so `scripts/check_secret_hygiene.py` stays as it is; an empty value counts as
    unset, and the comment line just above each says to leave it empty."""
    lines = _env_lines()
    active = [i for i, line in enumerate(lines) if re.match(rf"\s*{name}\s*=", line)]
    assert len(active) == 1, f".env.example assigns {name} {len(active)} times"
    assert lines[active[0]].strip() == f"{name}=", f"not empty: {lines[active[0]]}"
    above = lines[active[0] - 1]
    assert re.fullmatch(
        r"# Leave (it|these) empty to use the image's paths? \(MKC-537\)\.?", above
    ), f"no MKC-537 comment line above {name}: {above!r}"


def test_env_example_says_to_leave_them_unset() -> None:
    """Where a commented-out line names one of them, the file says to leave it unset."""
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    commented = [n for n in SETTINGS if re.search(rf"^\s*#\s*{n}\s*=", text, re.M)]
    if commented:
        assert re.search(r"leave (it |them )?unset to use the image'?s path", text, re.I), (
            f"commented out {commented}, but no line says to leave them unset"
        )
