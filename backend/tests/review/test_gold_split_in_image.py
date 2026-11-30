"""MKC-29 (PR #236 observation 6, moved here by the coordinator): the image ships
`backend/data/gold_split.yaml`.

The blind screen labels keys that have no draft yet (the 5 pinned MKC-25 keys); their side
comes from the split file. In the image `mkc` is installed into the venv, so
`mkc.gold.split.GOLD_SPLIT_FILE` (`parents[3] / "data"`) points where nothing is. The fix
pinned here, as for the operator list and the prompts (assumption 9): the runtime stage copies
the file and points `MKC_GOLD_SPLIT_FILE` at it.
"""

import re
from pathlib import Path, PurePosixPath

BACKEND = Path(__file__).resolve().parents[2]
DOCKERFILE = BACKEND / "Dockerfile"
SPLIT = "data/gold_split.yaml"


def _runtime() -> str:
    return DOCKERFILE.read_text(encoding="utf-8").split(" AS runtime", 1)[1]


def _shipped() -> set[PurePosixPath]:
    stage = _runtime()
    workdir = PurePosixPath(re.findall(r"^WORKDIR (\S+)", stage, re.M)[-1])
    copies = re.findall(r"^COPY (?!--from)(\S+) (\S+)$", stage, re.M)
    return {workdir / dest for src, dest in copies if src == SPLIT}


def test_the_runtime_stage_copies_the_split_file() -> None:
    assert (BACKEND / SPLIT).is_file()
    assert _shipped(), f"the runtime stage needs `COPY {SPLIT} <path>`"


def test_the_split_setting_points_at_the_shipped_file() -> None:
    env = re.search(r"MKC_GOLD_SPLIT_FILE=(\S+)", _runtime())
    assert env is not None, "the runtime stage must set MKC_GOLD_SPLIT_FILE"
    assert PurePosixPath(env.group(1)) in _shipped()
