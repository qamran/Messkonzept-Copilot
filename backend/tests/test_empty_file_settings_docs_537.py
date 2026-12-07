"""MKC-537 doc items (red checks, lane A, wave 16; rulings A-16-1 to A-16-3). Keyed on words.

- Rows 267-269 (lane A's block) each name MKC-537 or say "not used", at least one MKC-537.
- Back-pointers (A-16-2): one of rows 237-239 (the Codeliste resolver, MKC-523) and row 258
  (the report writer's clean-up, MKC-508; note 3's reason, A-16-3) name MKC-537.
- The runbook says an empty value of these settings counts as unset, so the image's path
  holds (the issue's interfaces: the runbook).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
NAMES = ("MKC_LBS_FILE", "MKC_OPERATORS_FILE", "MKC_RULES_FILE", "MKC_PROMPTS_DIR")


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, f"one row {number} in the decision log"
    return str(rows[0])


def test_rows_267_to_269_belong_to_mkc_537() -> None:
    rows = [_row(n) for n in (267, 268, 269)]
    for row in rows:
        assert "MKC-537" in row or re.search(r"\bnot used\b", row, re.I), row
    assert any("MKC-537" in row for row in rows), "at least one row records MKC-537"


def test_a_codeliste_row_points_to_mkc_537() -> None:
    assert any("MKC-537" in _row(n) for n in (237, 238, 239)), "rows 237-239 name MKC-537"


def test_row_258_points_to_mkc_537() -> None:
    assert "MKC-537" in _row(258), "row 258 names MKC-537 (note 3's reason, A-16-3)"


def test_the_runbook_says_an_empty_value_keeps_the_image_path() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    paragraphs = [p for p in re.split(r"\n\s*\n|\n(?=\s*[-*|] )", text) if p.strip()]
    hits = [
        p
        for p in paragraphs
        if "MKC-537" in p
        and re.search(r"\bempty\b", p, re.I)
        and re.search(r"\bimage\b", p, re.I)
        and any(name in p for name in NAMES)
    ]
    assert hits, "a runbook line (MKC-537): an empty value keeps the image's path"
