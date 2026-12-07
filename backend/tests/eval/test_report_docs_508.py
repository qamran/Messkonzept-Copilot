"""MKC-508 doc items (red checks, lane A, wave 15; PR #506 review comment 7455585109 notes 4
and 5; ruling A-508-2 (4) and (5)). Keyed on words, not on sentences.

- Note 5: the runbook names the hard-link limit of decision 205 (`os.link` needs a file system
  with hard links; on one without, the write fails and leaves no file).
- Note 4: the runbook says what an orphan `.md` (one without its `.json`, after a hard kill)
  means, and that stale `.tmp` files are cleaned on the next write of the suite.
- Rows 258-260 (lane A's block) each name MKC-508 or say "not used", at least one MKC-508.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"


def _paragraphs() -> list[str]:
    """The runbook's paragraphs and list items, one string each."""
    text = RUNBOOK.read_text(encoding="utf-8")
    return [p for p in re.split(r"\n\s*\n|\n(?=\s*[-*] )", text) if p.strip()]


def test_the_runbook_names_the_hard_link_limit() -> None:
    hits = [
        p
        for p in _paragraphs()
        if re.search(r"\bhard[- ]links?\b", p, re.I) and "205" in p and "file system" in p
    ]
    assert hits, "a runbook line: report files need a file system with hard links (decision 205)"


def test_the_runbook_says_what_an_orphan_markdown_means() -> None:
    hits = [
        p
        for p in _paragraphs()
        if re.search(r"\borphan", p, re.I) and "`.md`" in p and "`.json`" in p
    ]
    assert hits, "a runbook line: what a `.md` without its `.json` means"


def test_the_runbook_says_stale_temporaries_are_cleaned() -> None:
    hits = [
        p
        for p in _paragraphs()
        if ".tmp" in p and re.search(r"\b(clean|remov)", p, re.I) and re.search(r"stale|old", p)
    ]
    assert hits, "a runbook line: stale `.tmp` files are removed on the next write"


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, f"one row {number} in the decision log"
    return str(rows[0])


def test_rows_258_to_260_belong_to_mkc_508() -> None:
    rows = [_row(n) for n in (258, 259, 260)]
    for row in rows:
        assert "MKC-508" in row or "Not used" in row or "not used" in row, row
    assert any("MKC-508" in row for row in rows), "at least one row records MKC-508"
