"""MKC-288, success criterion 3: the decision log, the runbook and the status doc name the
revision of a committed record.

- Design doc section 18: row 139 names MKC-288 and records whether a revision is also a
  `review_decision` row or lives in `messkonzept_revision` alone (the lane brief's choice).
- Status doc: the lane's own section `## Revise a committed record (MKC-288)`.
- Runbook: a section naming MKC-288 that says to run `mkc advisor rules sync` after a
  revision (no auto-sync; the advisor's rule table is lane B's).
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
STATUS = ROOT / "docs" / "241120261430-project-status.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"


def _section(text: str, heading: str) -> str:
    assert heading in text, heading
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


def test_decision_139_records_the_revision_design() -> None:
    rows = [line for line in DESIGN.read_text("utf-8").splitlines() if line.startswith("| 139 |")]
    assert len(rows) == 1, rows
    [row] = rows
    assert "MKC-288" in row
    assert "messkonzept_revision" in row
    assert "review_decision" in row


def test_the_status_doc_has_the_lane_section() -> None:
    section = _section(STATUS.read_text("utf-8"), "## Revise a committed record (MKC-288)")
    assert "messkonzept_revision" in section
    assert "/api/catalogue/" in section


def test_the_runbook_says_to_sync_the_advisor_rules_after_a_revision() -> None:
    text = RUNBOOK.read_text("utf-8")
    headings = [line for line in text.splitlines() if line.startswith("## ") and "MKC-288" in line]
    assert len(headings) == 1, headings
    section = _section(text, headings[0])
    assert "mkc advisor rules sync" in section
    assert "Revise" in section
