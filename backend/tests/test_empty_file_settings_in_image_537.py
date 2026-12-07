"""MKC-537 (the issue's test line): an empty value in the environment of a process whose
image sets the variable.

Runs the built image, as `tests/reference/test_lbs_in_image.py` does: only when
`MKC_TEST_IMAGE` names it (CI's `image` job builds `mkc-backend:smoke`); skipped otherwise.
`docker run -e NAME=` hands the container the empty value, as Compose's `env_file` does
with a `.env` copied from `.env.example`. Each reader must still use the image's path and
find the file there. The same readers and child script as the local simulation in
`tests/test_empty_file_settings_537.py`.
"""

import json
import os
import shutil
import subprocess
from pathlib import PurePosixPath
from typing import Any

import pytest

from tests.test_empty_file_settings_537 import IMAGE_PATHS, READERS, RESOLVERS, script

IMAGE = os.environ.get("MKC_TEST_IMAGE")

pytestmark = [
    pytest.mark.skipif(not IMAGE, reason="MKC_TEST_IMAGE names no built image"),
    pytest.mark.skipif(shutil.which("docker") is None, reason="docker not installed"),
]


def _run(name: str, binding: str, mode: str) -> dict[str, Any]:
    command = ["docker", "run", "--rm", "-e", f"{name}=", "--entrypoint", "python", str(IMAGE)]
    done = subprocess.run(
        [*command, "-c", script(binding, mode)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    data: dict[str, Any] = json.loads(done.stdout.strip().splitlines()[-1])
    return data


@pytest.mark.parametrize(("name", "binding"), RESOLVERS, ids=[r[1].split()[-3] for r in RESOLVERS])
def test_an_empty_value_in_the_image_gives_the_shipped_path(name: str, binding: str) -> None:
    data = _run(name, binding, "call")
    assert data["path"] == IMAGE_PATHS[name], f"{name}='' resolved to {data['path']}"


@pytest.mark.parametrize(
    ("name", "binding", "mode"), READERS, ids=[f"{r[1].split()[1]}" for r in READERS]
)
def test_an_empty_value_in_the_image_makes_the_reader_read_the_shipped_file(
    name: str, binding: str, mode: str
) -> None:
    data = _run(name, binding, mode)
    seen = [PurePosixPath(str(p)) for p in data["seen"]]
    if mode == "read-dir":
        seen = [p.parent for p in seen if p.suffix == ".md"]
    else:
        seen = [p for p in seen if p.name == PurePosixPath(IMAGE_PATHS[name]).name]
    assert seen and str(seen[0]) == IMAGE_PATHS[name], f"{name}='': the reader read {seen}"
