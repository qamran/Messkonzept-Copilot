"""MKC-24 mutation pass (test agent): `scripts/check_gold.py` rules the first tests left
open. Each test kills a mutant that survived the first pass (labels from
`handoff/lane-a2.md`)."""

import shutil
import subprocess
import sys
from pathlib import Path

from tests.test_check_gold import ROOT, lane_a2, problems, status


def test_the_hours_end_at_a_word_boundary(tmp_path: Path) -> None:
    """chk-3: "user's timesheet" is not the pinned line."""
    line = "- **Berlin gold batch 1:** 12 concepts verified, 2.5 h of the user's timesheet"
    assert problems(status(tmp_path, lane_a2(line)))


def test_the_script_exits_1_when_the_line_is_missing(tmp_path: Path) -> None:
    """chk-7: run the script itself on a repo copy whose status doc lacks the line."""
    root = status(tmp_path, lane_a2())
    (root / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "check_gold.py", root / "scripts" / "check_gold.py")
    result = subprocess.run(
        [sys.executable, str(root / "scripts" / "check_gold.py")],
        cwd=root, capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert result.returncode == 1, result.stdout + result.stderr
    assert "Berlin gold batch 1" in result.stdout
