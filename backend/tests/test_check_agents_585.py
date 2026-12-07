"""MKC-585 (decision 282): `check_agents.py` pins the HANDOFF-outside-git and docs-only rules.

The coordinator's restart file is `internal/HANDOFF.md`, outside git; a docs-only PR gets
no `full-tests` label and no review agent. Each place in AGENTS.md that states the label or
the review names the docs-only exception, so the file does not contradict itself.
"""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_agents  # noqa: E402

PINS = [
    ("**Restart files.**", "internal/HANDOFF.md"),
    ("**Restart files.**", "decision 282"),
    ("- **Coordinator", "docs-only PR"),
    ("- **Review agent", "docs-only PR"),
    ("5. When a code PR", "docs-only PR"),
    ("- **The coordinator's own changes**", "docs-only PR"),
    ("- **The coordinator's own changes**", "no review agent"),
]


def test_the_head_passes() -> None:
    assert check_agents.problems(ROOT) == []


@pytest.mark.parametrize(("start", "term"), PINS)
def test_a_missing_pin_fails(tmp_path: Path, start: str, term: str) -> None:
    for name in ("AGENTS.md", "CLAUDE.md"):
        shutil.copy(ROOT / name, tmp_path / name)
    agents = tmp_path / "AGENTS.md"
    lines = agents.read_text(encoding="utf-8").splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.startswith(start)]
    assert len(hits) == 1, start
    assert term in lines[hits[0]], (start, term)
    lines[hits[0]] = lines[hits[0]].replace(term, "something else")
    agents.write_text("".join(lines), encoding="utf-8")
    found = check_agents.problems(tmp_path)
    assert any(term in p for p in found), found
