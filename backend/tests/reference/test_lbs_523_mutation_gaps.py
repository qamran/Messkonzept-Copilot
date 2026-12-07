"""MKC-523 mutation pass (test agent): gap tests for the CI step's survivors.

`test_lbs_523_docs.py` checks that a step sets `MKC_TEST_IMAGE` and names the image test.
These pin what makes the step work: it runs the test (not a `--deselect` of it) from
`backend`, after the Compose smoke test, on the image that test built.
"""

import shlex
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
CI = ROOT / ".github" / "workflows" / "ci.yml"
SMOKE = ROOT / "scripts" / "compose_smoke.sh"
TEST = "tests/reference/test_lbs_in_image.py"
SKIPS = {"--deselect", "--ignore", "--ignore-glob", "-k"}


def _steps() -> list[dict[str, Any]]:
    workflow = yaml.safe_load(CI.read_text(encoding="utf-8"))
    return list(workflow["jobs"]["image"]["steps"])


def _image_test_step() -> tuple[int, dict[str, Any]]:
    found = [
        (i, s)
        for i, s in enumerate(_steps())
        if "MKC_TEST_IMAGE" in (s.get("env") or {}) and TEST in str(s.get("run", ""))
    ]
    assert len(found) == 1, "one image-job step sets MKC_TEST_IMAGE and names the image test"
    return found[0]


def test_the_step_runs_the_image_test_as_a_test_path() -> None:
    _, step = _image_test_step()
    words = shlex.split(str(step["run"]))
    assert "pytest" in words
    places = [i for i, w in enumerate(words) if w == TEST]
    assert places, f"{TEST} is an argument of its own"
    assert all(i > words.index("pytest") for i in places)
    assert not any(words[i - 1] in SKIPS for i in places), "the image test must run, not be skipped"


def test_the_step_runs_from_backend() -> None:
    _, step = _image_test_step()
    assert step.get("working-directory") == "backend", "the test path is relative to backend"


def test_the_step_uses_the_image_the_smoke_test_built_after_it() -> None:
    index, step = _image_test_step()
    image = str(step["env"]["MKC_TEST_IMAGE"])
    assert image in SMOKE.read_text(encoding="utf-8"), f"compose_smoke.sh builds no {image}"
    smoke = [i for i, s in enumerate(_steps()) if "compose_smoke.sh" in str(s.get("run", ""))]
    assert smoke and smoke[0] < index, "the image test runs after the Compose smoke test"
