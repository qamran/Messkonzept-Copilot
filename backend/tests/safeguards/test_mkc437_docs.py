"""MKC-437 docs (coordinator rulings 1, 3 and 13; PR #435 note 3).

- The runbook's "Limits and retries" settings table has a row for
  `MKC_ITEM_MAX_CALLS_PER_REPLY` (default 8) that names the refusal `reply_call_cap`.
- The runbook's E5 section names `--allow-existing-runs`.
- The design doc's decision log has rows 179, 180 and 181, each naming MKC-437 or marked
  "not used".
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"


def section(text: str, heading: str) -> str:
    start = text.index(heading)
    level = heading.split(" ", 1)[0]
    end = text.find(f"\n{level} ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def test_the_limits_table_names_the_per_reply_cap() -> None:
    limits = section(RUNBOOK.read_text(encoding="utf-8"), "## Limits and retries")
    table = section(limits, "### Settings")
    rows = [r for r in table.splitlines() if r.startswith("| `MKC_ITEM_MAX_CALLS_PER_REPLY` |")]
    assert len(rows) == 1
    cells = [c.strip() for c in rows[0].strip("|").split("|")]
    assert cells[1] == "8"
    assert "reply_call_cap" in cells[2]


def test_the_e5_section_names_the_flag() -> None:
    e5 = section(RUNBOOK.read_text(encoding="utf-8"), "## Safeguard suite, E5 (MKC-33)")
    assert "--allow-existing-runs" in e5


def test_the_decision_log_has_the_lanes_numbers() -> None:
    text = DESIGN.read_text(encoding="utf-8")
    for number in (179, 180, 181):
        rows = re.findall(rf"^\| {number} \|.*$", text, re.M)
        assert len(rows) == 1, number
        assert "MKC-437" in rows[0] or "not used" in rows[0], number
