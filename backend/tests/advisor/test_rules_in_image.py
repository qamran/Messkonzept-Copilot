"""MKC-37 (ruling E): the image ships the advisor's data files, as for the gold split.

In the image `mkc` is installed into the venv, so `RULES_FILE` and the Codeliste default
(`parents[3] / "data"`) point where nothing is. The runtime stage copies `rules.yaml` and
`lbs_structures.yaml` and points `MKC_RULES_FILE` and `MKC_LBS_FILE` at them; `rules_path()`
and `lbs_path()` follow the settings, so `mkc advisor rules sync`, the review form's Codeliste
check and `GET /api/advisor/lbs` work there.
"""

import re
from pathlib import Path, PurePosixPath

import pytest

from mkc.advisor.rules import RULES_FILE, lbs_path, rules_path
from mkc.reference.lbs import DEFAULT_PATH

BACKEND = Path(__file__).resolve().parents[2]
DOCKERFILE = BACKEND / "Dockerfile"
FILES = {"MKC_RULES_FILE": "data/rules.yaml", "MKC_LBS_FILE": "data/lbs_structures.yaml"}


def _runtime() -> str:
    return DOCKERFILE.read_text(encoding="utf-8").split(" AS runtime", 1)[1]


def _shipped(source: str) -> set[PurePosixPath]:
    stage = _runtime()
    workdir = PurePosixPath(re.findall(r"^WORKDIR (\S+)", stage, re.M)[-1])
    copies = re.findall(r"^COPY (?!--from)(\S+) (\S+)$", stage, re.M)
    return {workdir / dest for src, dest in copies if src == source}


@pytest.mark.parametrize(("env", "source"), FILES.items())
def test_the_image_ships_the_file_and_points_at_it(env: str, source: str) -> None:
    assert (BACKEND / source).is_file()
    assert _shipped(source), f"the runtime stage needs `COPY {source} <path>`"
    found = re.search(rf"{env}=(\S+)", _runtime())
    assert found is not None, f"the runtime stage must set {env}"
    assert PurePosixPath(found.group(1)) in _shipped(source)


def test_paths_follow_the_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    assert (rules_path(), lbs_path()) == (RULES_FILE, DEFAULT_PATH)
    monkeypatch.setenv("MKC_RULES_FILE", str(tmp_path / "r.yaml"))
    monkeypatch.setenv("MKC_LBS_FILE", str(tmp_path / "l.yaml"))
    assert (rules_path(), lbs_path()) == (tmp_path / "r.yaml", tmp_path / "l.yaml")
