"""MKC-393 docs (AGENTS.md "Docs stay current"; coordinator ruling 1: decisions 188-190).

- The design doc's decision log (section 18) has rows 188, 189 and 190, each naming MKC-393
  or marked "not used"; at least one records an MKC-393 decision.
- The backlog has an entry `### MKC-393:` (like MKC-392's) that names its decisions.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
BACKLOG = ROOT / "docs" / "superpowers" / "plans" / "241120261500-ticket-backlog.md"
NUMBERS = (188, 189, 190)


def _rows(text: str, number: int) -> list[str]:
    return re.findall(rf"^\| {number} \|.*$", text, re.M)


def test_the_decision_log_has_rows_188_to_190() -> None:
    text = DESIGN.read_text(encoding="utf-8")
    used = []
    for number in NUMBERS:
        rows = _rows(text, number)
        assert len(rows) == 1, number
        assert "MKC-393" in rows[0] or "not used" in rows[0].lower(), number
        used += [number] if "MKC-393" in rows[0] else []
    assert used, "at least one of 188-190 records an MKC-393 decision"


def test_the_backlog_has_an_mkc_393_entry() -> None:
    text = BACKLOG.read_text(encoding="utf-8")
    headings = re.findall(r"^### MKC-393:.*$", text, re.M)
    assert len(headings) == 1, headings
    start = text.index(headings[0])
    end = text.find("\n## ", start)
    end = min(e for e in (end, text.find("\n### ", start + 1)) if e != -1)
    entry = text[start:end]
    assert "188" in entry, "the entry names its decisions"
