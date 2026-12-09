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


def test_the_job_mounts_the_blob_cache_of_the_image() -> None:
    """The eval Job mounts an emptyDir where the image's package caches PDFs without Storage
    (`LOCAL_CACHE_DIR`, next to the package): a Python upgrade moves it, and this fails."""
    import re
    from pathlib import Path

    job = Path(__file__).resolve().parents[2] / "deploy/helm/mkc/templates/eval-job.yaml"
    mount = re.search(r"- name: blobs\s*\n\s*mountPath:\s*(\S+)", job.read_text(encoding="utf-8"))
    assert mount, "the Job mounts the blob cache"
    done = _python("from mkc.extraction.storage import LOCAL_CACHE_DIR as d; print(d.parent)")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == mount.group(1)


def test_kubectl_cp_finds_tar_in_the_image() -> None:
    done = _python("import shutil; print(shutil.which('tar'))")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() not in ("", "None"), done.stdout
