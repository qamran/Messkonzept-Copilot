"""MKC-26 ruling 5 (PR #225 finding 5): the image ships `backend/prompts/`.

The image installs `mkc` into the venv (not editable), so `SCHEMA_FILE` (`parents[3] /
"prompts"`) points into `/app/.venv/lib/python3.12/` there, where nothing is. The fix pinned
here (assumption 12, like `MKC_OPERATORS_FILE`): the runtime stage copies `prompts` into the
image and points the setting `MKC_PROMPTS_DIR` at it; `read_diagram` reads its prompt from that
folder (`test_read_diagram.py::test_the_prompt_dir_setting_is_honoured`).
"""

import re
from pathlib import Path, PurePosixPath

BACKEND = Path(__file__).resolve().parents[2]
DOCKERFILE = BACKEND / "Dockerfile"


def runtime() -> str:
    return DOCKERFILE.read_text(encoding="utf-8").split(" AS runtime", 1)[1]


def shipped_prompts() -> set[PurePosixPath]:
    stage = runtime()
    workdir = PurePosixPath(re.findall(r"^WORKDIR (\S+)", stage, re.M)[-1])
    copies = re.findall(r"^COPY (?!--from)(\S+) (\S+)$", stage, re.M)
    return {workdir / dest for src, dest in copies if src.rstrip("/") == "prompts"}


def test_the_runtime_stage_copies_the_prompts() -> None:
    assert shipped_prompts(), "the runtime stage needs `COPY prompts <dir>`"


def test_the_prompts_setting_points_at_the_shipped_folder() -> None:
    env = re.search(r"MKC_PROMPTS_DIR=(\S+)", runtime())
    assert env is not None, "the runtime stage must set MKC_PROMPTS_DIR"
    assert PurePosixPath(env.group(1)) in shipped_prompts()


def test_the_prompt_files_are_not_ignored_by_docker() -> None:
    ignore = BACKEND / ".dockerignore"
    lines = ignore.read_text(encoding="utf-8").splitlines() if ignore.exists() else []
    assert not [ln for ln in lines if ln.strip().rstrip("/") in {"prompts", "prompts/*", "*.md"}]


def test_the_repo_has_the_files_the_image_needs() -> None:
    assert (BACKEND / "prompts" / "read_diagram.v1.md").is_file()
    assert (BACKEND / "prompts" / "messkonzept_draft.schema.json").is_file()
