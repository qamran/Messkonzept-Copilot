"""MKC-626: the eval files ship in the image and are found through a setting.

`MKC_EVAL_DIR` names the eval folder (the repo's `eval/`). Empty keeps the repo folder next
to the source; the image ships the folder at `/app/eval` and sets the variable to it; an
empty value in the image still lands there (`data_path`, decision 267). Every reader of the
folder (the report writer, E3, E6, E7, E8, the gate and the Models page) takes its path from
`mkc.eval.paths.eval_path`, so a Job in the cluster finds the sets, the candidate files and the
committed reports.

The image layout is simulated as in `tests/test_empty_file_settings_537.py`: `src/mkc`
copied into a venv-like folder, a child Python that imports that copy.
"""

import re
from pathlib import Path

import pytest

from mkc.config import IMAGE_PATHS
from mkc.eval.paths import eval_path
from tests.test_empty_file_settings_537 import DOCKERFILE, ROOT, image_site, run_in

__all__ = ["image_site"]  # the fixture, used by name below

IMAGE_EVAL = "/app/eval"

# (import line binding `f` to a zero-argument callable, the path under the eval folder)
READERS = [
    ("from mkc.eval.report import REPORTS_DIR as p", "reports"),
    ("from mkc.eval.e6 import CANDIDATES_FILE as p", "e6/candidates.yaml"),
    ("from mkc.eval.e3_sets import SETS_DIR as p", "e3"),
    ("from mkc.eval.e7_set import SET_FILE as p", "e7/questions.yaml"),
    ("from mkc.eval.e8_sets import SETS_DIR as p", "e8"),
    ("from mkc.eval.gate import BASELINE_FILE as p", "gate/baseline.json"),
    ("from mkc.eval.gate_e1 import SUBSET_FILE as p", "gate/subset.yaml"),
    ("from mkc.api.models_admin import REPORTS_DIR as p", "reports"),
    ("from mkc.api.models_admin import CANDIDATES_FILE as p", "e6/candidates.yaml"),
]
IDS = [r[0].split()[1] + "." + r[0].split()[3] for r in READERS]


def test_the_image_path_is_app_eval() -> None:
    assert IMAGE_PATHS["MKC_EVAL_DIR"] == IMAGE_EVAL


def test_the_dockerfile_ships_the_eval_folder() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert re.search(r"^COPY --from=eval \. \./eval$", text, re.M), "COPY --from=eval . ./eval"
    assert re.search(rf"^ENV MKC_EVAL_DIR={IMAGE_EVAL}$", text, re.M)


def test_a_set_value_wins(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("MKC_EVAL_DIR", str(tmp_path))
    assert eval_path("e6", "candidates.yaml") == tmp_path / "e6" / "candidates.yaml"


def test_an_empty_value_in_the_repo_gives_the_repo_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MKC_EVAL_DIR", "")
    assert eval_path() == ROOT / "eval"
    assert eval_path("reports") == ROOT / "eval" / "reports"


@pytest.mark.parametrize(("binding", "under"), READERS, ids=IDS)
def test_the_reader_in_the_image_uses_the_image_folder(
    image_site: Path, binding: str, under: str
) -> None:
    data = run_in(image_site, binding + "\nf = lambda: p", "call", {"MKC_EVAL_DIR": ""})
    assert data["path"] == f"{IMAGE_EVAL}/{under}", f"{binding}: {data['path']}"


@pytest.mark.parametrize(("binding", "under"), READERS[:2], ids=IDS[:2])
def test_a_set_value_wins_in_the_image(image_site: Path, binding: str, under: str) -> None:
    data = run_in(image_site, binding + "\nf = lambda: p", "call", {"MKC_EVAL_DIR": "/srv/ev"})
    assert data["path"] == f"/srv/ev/{under}", data["path"]


def test_another_invalid_setting_does_not_stop_the_import(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The readers resolve the folder at import: `mkc --help` must not die on a bad setting."""
    monkeypatch.setenv("MKC_MODEL_MODE", "bogus")
    monkeypatch.setenv("MKC_EVAL_DIR", str(tmp_path))
    assert eval_path("reports") == tmp_path / "reports"
