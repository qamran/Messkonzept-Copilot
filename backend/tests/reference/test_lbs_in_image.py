"""MKC-523 (ruling A-2): the built image finds the Codeliste for every reader.

The image installs `mkc` non-editable into the venv, so the repo default
(`parents[3] / "data"`) resolves to `/app/.venv/lib/python3.12/data/lbs_structures.yaml`,
where nothing is. The runtime stage ships the file at `/app/data/lbs_structures.yaml` and
sets `MKC_LBS_FILE` to it. These tests run the real image, as
`tests/extraction/test_image_operators.py` does: only when `MKC_TEST_IMAGE` names a built
image (CI's `image` job: `mkc-backend:smoke`, from `scripts/compose_smoke.sh`); skipped
otherwise, so a plain `pytest` never builds one.

`mkc.reference.sync.main` needs a database, and the container has none: the script stubs
`get_session` and `sync_lbs`, so the run shows only whether the file was found and read.
"""

import os
import shutil
import subprocess

import pytest

IMAGE = os.environ.get("MKC_TEST_IMAGE")
SHIPPED = "/app/data/lbs_structures.yaml"

pytestmark = [
    pytest.mark.skipif(not IMAGE, reason="MKC_TEST_IMAGE names no built image"),
    pytest.mark.skipif(shutil.which("docker") is None, reason="docker not installed"),
]


def _python(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "run", "--rm", "--entrypoint", "python", str(IMAGE), "-c", script],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_load_lbs_with_no_argument_finds_the_file_in_the_image() -> None:
    script = (
        "from mkc.reference.lbs import lbs_path, load_lbs, load_lbs_source; "
        "print(lbs_path()); print(len(load_lbs())); print(load_lbs_source().version)"
    )
    done = _python(script)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split("\n")[:3] == [SHIPPED, "15", "1.0"], done.stdout


def test_mkc_load_lbs_finds_the_file_in_the_image() -> None:
    script = (
        "import contextlib, mkc.reference.sync as s; "
        "s.get_session = lambda: contextlib.nullcontext(None); "
        "s.sync_lbs = lambda session, structures, source: len(structures); "
        "raise SystemExit(s.main())"
    )
    done = _python(script)
    assert done.returncode == 0, done.stderr
    assert "lbs_structure: 15 rows from " in done.stdout, done.stdout
