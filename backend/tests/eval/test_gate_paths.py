"""MKC-35 (CI eval gate), red tests: which changed files make the gate run (rulings H1, H3).

The gate is one `ci` job that always runs (no `paths:` filter). It reads the PR's changed
files itself and runs the eval only when prompts, models, extraction, rules or retrieval
changed; otherwise it skips at EUR 0. The path list lives in one place: `mkc.eval.gate`.

Pinned interfaces (the development agent builds them):

- `mkc.eval.gate.GATE_PATHS: Mapping[str, tuple[str, ...]]`: area -> repo-relative posix
  prefixes (a directory ends with `/`). The areas are exactly `prompts`, `models`,
  `extraction`, `rules`, `retrieval`.
- `mkc.eval.gate.classify(changed: Iterable[str]) -> Changes` with `areas` (a set of area
  names), `run: bool` (some area changed) and `needs_live: bool` (prompts or models changed:
  their replay keys miss, ruling H3).
- `mkc.eval.gate.changed_files(base: str, *, cwd: Path) -> list[str]`: the files the branch
  changed since its merge base with `base` (three dots: commits on `base` after the branch
  point do not count); a rename counts both names.

The module is imported in a fixture, so a missing module fails each test, not collection.
"""

import importlib
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
AREAS = {"prompts", "models", "extraction", "rules", "retrieval"}


class _LazyGate:
    """`mkc.eval.gate`, imported on first use: before it exists each test fails on the
    import (ModuleNotFoundError) instead of erroring in a fixture."""

    def __getattr__(self, name: str) -> Any:
        return getattr(importlib.import_module("mkc.eval.gate"), name)


@pytest.fixture
def gate() -> ModuleType:
    return _LazyGate()  # type: ignore[return-value]


def test_the_path_list_names_the_five_areas(gate: ModuleType) -> None:
    assert set(gate.GATE_PATHS) == AREAS
    assert all(gate.GATE_PATHS[area] for area in AREAS), "every area needs a prefix"


def test_every_listed_prefix_exists_in_the_repo(gate: ModuleType) -> None:
    for area, prefixes in gate.GATE_PATHS.items():
        for prefix in prefixes:
            assert not prefix.startswith(("/", "./")) and "\\" not in prefix, prefix
            assert (ROOT / prefix).exists(), f"{area}: {prefix} is not in the repo"


@pytest.mark.parametrize(
    ("path", "area"),
    [
        ("backend/prompts/infer_lbs.v1.md", "prompts"),
        ("backend/prompts/messkonzept_draft.schema.json", "prompts"),
        ("backend/src/mkc/models/models.yaml", "models"),
        ("backend/src/mkc/models/client.py", "models"),
        ("backend/src/mkc/extraction/infer.py", "extraction"),
        ("backend/src/mkc/harness/loop.py", "extraction"),
        ("backend/src/mkc/advisor/rules.py", "rules"),
        ("backend/data/rules.yaml", "rules"),
        ("backend/src/mkc/rag/retriever.py", "retrieval"),
    ],
)
def test_a_watched_path_makes_the_gate_run(gate: ModuleType, path: str, area: str) -> None:
    changes = gate.classify([path])
    assert area in changes.areas
    assert changes.run is True


@pytest.mark.parametrize(
    "changed",
    [
        [],
        ["README.md"],
        ["docs/adr/241120261456-adr-005-ticket-workflow.md", "handoff/lane-h.md"],
        ["frontend/src/App.tsx", "frontend/package.json"],
        [".github/workflows/cd.yml", "scripts/check_workflows.py"],
        ["backend/src/mkc/ragged.py", "backend/src/mkc/models_extra.py"],  # near misses
        ["backend/prompts_old/infer_lbs.v1.md", "backend/src/mkc/api/app.py"],
    ],
)
def test_an_unrelated_change_does_not_run_the_gate(gate: ModuleType, changed: list[str]) -> None:
    changes = gate.classify(changed)
    assert changes.run is False
    assert not changes.areas
    assert changes.needs_live is False


@pytest.mark.parametrize(
    ("changed", "needs_live"),
    [
        (["backend/prompts/read_diagram.v1.md"], True),
        (["backend/src/mkc/models/models.yaml"], True),
        (["backend/src/mkc/extraction/validate.py"], False),
        (["backend/src/mkc/rag/answer.py", "backend/data/rules.yaml"], False),
        (["backend/src/mkc/harness/tools.py", "backend/prompts/infer_lbs.v1.md"], True),
    ],
)
def test_only_prompts_or_models_need_the_live_path(
    gate: ModuleType, changed: list[str], needs_live: bool
) -> None:
    assert gate.classify(changed).needs_live is needs_live


def test_one_watched_file_among_unrelated_ones_runs_the_gate(gate: ModuleType) -> None:
    changes = gate.classify(["README.md", "backend/src/mkc/rag/loader.py", "frontend/x.ts"])
    assert changes.run is True
    assert changes.areas == {"retrieval"}


# --- changed_files: a throwaway repo under tmp_path (CI's checkout is shallow) -----------


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return done.stdout


def _commit(repo: Path, files: dict[str, str], message: str) -> None:
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "gate test")
    _git(repo, "config", "user.email", "gate-test@example.invalid")
    _git(repo, "config", "commit.gpgsign", "false")
    _commit(repo, {"README.md": "base\n", "backend/prompts/p.v1.md": "prompt\n"}, "base")
    return repo


def test_changed_files_lists_the_branch_changes_only(gate: ModuleType, repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "feature")
    _commit(repo, {"docs/a.md": "a\n"}, "branch change")
    _git(repo, "checkout", "-q", "main")
    _commit(repo, {"backend/src/mkc/rag/x.py": "x = 1\n"}, "main moved on")
    _git(repo, "checkout", "-q", "feature")
    assert sorted(gate.changed_files("main", cwd=repo)) == ["docs/a.md"]


def test_changed_files_counts_both_names_of_a_rename(gate: ModuleType, repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "feature")
    (repo / "docs").mkdir()
    _git(repo, "mv", "backend/prompts/p.v1.md", "docs/p.v1.md")
    _git(repo, "commit", "-q", "-m", "move the prompt out")
    found = set(gate.changed_files("main", cwd=repo))
    assert {"backend/prompts/p.v1.md", "docs/p.v1.md"} <= found
    assert gate.classify(sorted(found)).needs_live is True
