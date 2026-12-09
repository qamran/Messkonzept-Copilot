"""MKC-626: the built image holds the eval files and its readers find them.

Runs the built image, as `tests/reference/test_lbs_in_image.py` does: only when
`MKC_TEST_IMAGE` names it (CI's `image` job builds `mkc-backend:smoke`); skipped otherwise.
"""

import os
import shutil
import subprocess

import pytest

IMAGE = os.environ.get("MKC_TEST_IMAGE")

pytestmark = [
    pytest.mark.skipif(not IMAGE, reason="MKC_TEST_IMAGE names no built image"),
    pytest.mark.skipif(shutil.which("docker") is None, reason="docker not installed"),
]

SHIPPED = [
    "/app/eval/e6/candidates.yaml",
    "/app/eval/e3/stromnetz-berlin.yaml",
    "/app/eval/e4/items.yaml",
    "/app/eval/e7/questions.yaml",
    "/app/eval/e8/stated.yaml",
    "/app/eval/gate/subset.yaml",
    "/app/eval/gate/baseline.json",
]


def _python(script: str, *env: str) -> subprocess.CompletedProcess[str]:
    flags = [part for name in env for part in ("-e", name)]
    return subprocess.run(
        ["docker", "run", "--rm", *flags, "--entrypoint", "python", str(IMAGE), "-c", script],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_the_eval_files_are_in_the_image() -> None:
    script = f"import pathlib; print([p for p in {SHIPPED!r} if not pathlib.Path(p).is_file()])"
    done = _python(script)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "[]", f"missing in the image: {done.stdout}"


@pytest.mark.parametrize("env", [(), ("MKC_EVAL_DIR=",)], ids=["image env", "empty value"])
def test_the_readers_find_the_files(env: tuple[str, ...]) -> None:
    script = (
        "from mkc.eval.e6 import CANDIDATES_FILE as c; "
        "from mkc.eval.report import REPORTS_DIR as r; "
        "from mkc.api.models_admin import CANDIDATES_FILE as m; "
        "print(c, c.is_file(), r, r.is_dir(), m, m.is_file())"
    )
    done = _python(script, *env)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == [
        "/app/eval/e6/candidates.yaml", "True",
        "/app/eval/reports", "True",
        "/app/eval/e6/candidates.yaml", "True",
    ], done.stdout  # fmt: skip
