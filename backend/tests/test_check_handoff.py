"""MKC-168.2: `scripts/check_handoff.py` checks every lane file (MKC-585: HANDOFF.md is
outside git)."""

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_handoff  # noqa: E402

# MKC-305: the template's stamp, read from the file, so an edit that bumps it passes.
TEMPLATE_STAMP = re.search(
    r"\*\*Last updated:\*\* \d{2}\.\d{2}\.\d{4}, \d{2}:\d{2}",
    (ROOT / "handoff" / "TEMPLATE.md").read_text(encoding="utf-8"),
)
assert TEMPLATE_STAMP, "handoff/TEMPLATE.md has no stamp"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "handoff", tmp_path / "handoff")
    status = "docs/241120261430-project-status.md"  # MKC-396 (4): its state words
    (tmp_path / "docs").mkdir()
    shutil.copy(ROOT / status, tmp_path / status)
    for lane in (tmp_path / "handoff").glob("lane-*.md"):
        lane.unlink()
    return tmp_path


def test_the_repo_passes() -> None:
    assert check_handoff.problems(ROOT) == []


def test_no_lane_files_is_valid(root: Path) -> None:
    assert check_handoff.problems(root) == []


def test_a_lane_file_made_from_the_template_passes(root: Path) -> None:
    shutil.copy(root / "handoff" / "TEMPLATE.md", root / "handoff" / "lane-a.md")
    assert check_handoff.problems(root) == []


@pytest.mark.parametrize(
    "drop",
    ["## In progress", "## Next steps", "## Recent log", TEMPLATE_STAMP.group(0)],
)
def test_a_lane_file_without_a_part_fails(root: Path, drop: str) -> None:
    text = (root / "handoff" / "TEMPLATE.md").read_text(encoding="utf-8")
    assert drop in text
    (root / "handoff" / "lane-b.md").write_text(text.replace(drop, ""), encoding="utf-8")
    found = check_handoff.problems(root)
    assert found and all(p.startswith("handoff/lane-b.md:") for p in found), found


def test_the_template_must_exist(root: Path) -> None:
    (root / "handoff" / "TEMPLATE.md").unlink()
    assert "handoff/TEMPLATE.md: file missing" in check_handoff.problems(root)


def test_handoff_md_is_not_needed(root: Path) -> None:
    """MKC-585: the coordinator's HANDOFF.md lives in the gitignored internal/ folder."""
    assert not (root / "HANDOFF.md").exists()
    assert check_handoff.problems(root) == []
