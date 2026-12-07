"""MKC-58 (lane brief ruling C-1): the local embedding model comes from the optional extra
`local-embeddings`; the default `uv sync` (no extra), the image (`uv sync --no-dev`) and CI
install no local-model package. A check reading `pyproject.toml`, the Dockerfile and the CI
workflow; no install is run.

Red until the coordinator's go adds the extra: `test_the_extra_names_the_local_package`.
The other tests are guards (green today) that keep the package out of every default install.
"""

import re
import tomllib
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
EXTRA = "local-embeddings"
LOCAL_PACKAGES = {"sentence-transformers", "torch", "transformers"}


def _pyproject() -> dict[str, Any]:
    return tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))


def _name(requirement: str) -> str:
    """The normalised distribution name of a PEP 508 requirement string."""
    match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
    assert match, requirement
    return re.sub(r"[-_.]+", "-", match.group(1)).lower()


def test_the_extra_names_the_local_package() -> None:
    extras = _pyproject()["project"].get("optional-dependencies", {})
    assert EXTRA in extras, f"no [project.optional-dependencies] {EXTRA!r}"
    assert "sentence-transformers" in {_name(r) for r in extras[EXTRA]}


def test_no_default_install_carries_a_local_model_package() -> None:
    data = _pyproject()
    default = {_name(r) for r in data["project"]["dependencies"]}
    assert not default & LOCAL_PACKAGES
    for group, requirements in data.get("dependency-groups", {}).items():
        names = {_name(r) for r in requirements if isinstance(r, str)}
        assert not names & LOCAL_PACKAGES, f"dependency group {group!r}"
    uv = data.get("tool", {}).get("uv", {})
    assert uv.get("default-groups", ["dev"]) in (["dev"], "dev")
    other_extras = {
        name: {_name(r) for r in reqs}
        for name, reqs in data["project"].get("optional-dependencies", {}).items()
        if name != EXTRA
    }
    assert not any(names & LOCAL_PACKAGES for names in other_extras.values()), other_extras


def _sync_lines(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if "uv sync" in line]


def test_the_image_and_ci_install_no_extra() -> None:
    files = [
        BACKEND / "Dockerfile",
        ROOT / ".github" / "workflows" / "ci.yml",
        ROOT / "scripts" / "pre_pr.sh",
    ]
    lines = [(path.name, line) for path in files for line in _sync_lines(path)]
    assert lines, "no `uv sync` line found"
    for name, line in lines:
        assert "--extra" not in line and "--all-extras" not in line, f"{name}: {line.strip()}"
