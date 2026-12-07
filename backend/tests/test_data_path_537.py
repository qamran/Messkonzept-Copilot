"""MKC-537 (development agent): `mkc.config.data_path` and `IMAGE_PATHS` (decision 267).

The red acceptance tests check each resolver in a simulated image; these pin the shared
rule itself and keep `IMAGE_PATHS` equal to the Dockerfile's `ENV` lines.
"""

from pathlib import Path, PurePosixPath

from mkc.config import IMAGE_PATHS, data_path
from tests.test_empty_file_settings_537 import IMAGE_PATHS as DOCKERFILE_PATHS


def test_image_paths_are_the_dockerfiles() -> None:
    assert IMAGE_PATHS == DOCKERFILE_PATHS


def test_a_set_value_wins_also_when_nothing_is_there(tmp_path: Path) -> None:
    named = tmp_path / "missing.yaml"
    repo = tmp_path / "repo.yaml"
    repo.write_text("x", encoding="utf-8")
    assert data_path(str(named), repo, "MKC_LBS_FILE") == named


def test_an_empty_value_gives_the_repo_file_when_it_is_there(tmp_path: Path) -> None:
    repo = tmp_path / "repo.yaml"
    repo.write_text("x", encoding="utf-8")
    assert data_path("", repo, "MKC_LBS_FILE") == repo


def test_an_empty_value_gives_the_repo_folder_when_it_is_there(tmp_path: Path) -> None:
    assert data_path("", tmp_path, "MKC_PROMPTS_DIR") == tmp_path


def test_an_empty_value_without_the_repo_file_gives_the_image_path(tmp_path: Path) -> None:
    for name, image in IMAGE_PATHS.items():
        path = data_path("", tmp_path / "missing", name)
        assert PurePosixPath(path.as_posix()) == PurePosixPath(image), name
