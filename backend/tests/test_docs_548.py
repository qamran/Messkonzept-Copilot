"""MKC-548 docs (lane H, ruling H-16-6), red tests: the tag row and the runbook line.

- Row 271 (scope 2, ruling H-16-2) says a tag is refused fail-closed in `ci.yml` and
  `restore-test.yml`, and why: no live GitHub test is possible here.
- Row 270 (scope 1, rulings H-16-1 and H-16-5) says no scalar value is read as keys; rows 249
  (5) and 250 (4) point to it; row 272 is marked not used.
- The runbook's "CI eval gate (MKC-35)" section has one line for scope 3: another PR that
  touches `ci.yml` can fail the check after an update from `main`.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
HEADING = "## CI eval gate (MKC-35)"
SCOPE_3 = "- **Other PRs that touch `ci.yml`"


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, number
    return rows[0]


def _section() -> str:
    text = RUNBOOK.read_text(encoding="utf-8")
    assert HEADING in text, f"the runbook has no '{HEADING}' section"
    start = text.index(HEADING)
    end = text.find("\n## ", start + len(HEADING))
    return text[start:] if end == -1 else text[start:end]


def test_row_271_refuses_a_tag_fail_closed_and_says_why() -> None:
    row = _row(271)
    assert "MKC-548" in row and "H-16-2" in row
    assert "`!!str needs:`" in row and "`!!str defaults:`" in row
    assert "fail closed" in row
    assert "no live GitHub test" in row
    assert "`ci.yml`" in row and "`restore-test.yml`" in row


def test_row_270_reads_no_scalar_value_as_keys() -> None:
    row = _row(270)
    assert "MKC-548" in row and "H-16-1" in row and "H-16-5" in row
    assert "block scalar" in row and "plain" in row
    assert "`run: ls *tmp`" in row


def test_rows_249_and_250_point_to_row_270() -> None:
    for number in (249, 250):
        row = _row(number)
        assert "MKC-548" in row and "decision 270" in row and "decision 271" in row, number


def test_row_272_is_not_used() -> None:
    assert _row(272).startswith("| 272 | Not used")


def test_the_runbook_says_other_prs_touching_ci_can_fail_the_check() -> None:
    lines = [line for line in _section().splitlines() if line.startswith(SCOPE_3)]
    assert len(lines) == 1, f"one line starting {SCOPE_3!r} in '{HEADING}'"
    line = lines[0]
    assert "scripts/check_workflows.py" in line
    assert "update from `main`" in line
    assert "decision 270" in line and "decision 271" in line
