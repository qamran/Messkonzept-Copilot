"""MKC-595.15 (issue #610), success criterion 4: decision 288, the runbook and the plan
describe the "Operators and sources" page; no live call.

Pinned (test agent):
- design doc section 18 has one row `| 288 |` naming `MKC-595.15` (or `#610`),
  `GET /api/operators`, the page `/operators`, `operators.yaml` and that no live call was made;
- the runbook has a section whose heading names "operator" and that points to the page
  (`/operators`, "Operators and sources"): adding an operator is checked there;
- the plan of MKC-595 has a section `MKC-595.15` naming `/operators`.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
PAGE = re.compile(r"(?<![\w/])/operators(?!\w|\.\w)")
"""The page's path: not `/api/operators`, not `data/operators.yaml`."""
PLAN = ROOT / "docs" / "superpowers" / "plans" / "081220261410-mkc-595-ui-direction-b.md"


def _sections(text: str, heading: str) -> list[str]:
    """Every Markdown section (any level) whose heading matches `heading`, to the next
    heading of the same or a higher level."""
    found: list[str] = []
    for match in re.finditer(rf"^(#+) [^\n]*{heading}[^\n]*$", text, re.M | re.I):
        level = len(match.group(1))
        end = re.compile(rf"^#{{1,{level}}} ", re.M).search(text, match.end())
        found.append(text[match.start() : end.start() if end else len(text)])
    return found


def test_decision_288_describes_the_page() -> None:
    rows = re.findall(r"^\| 288 \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, "one decision row 288"
    row = rows[0]
    assert "MKC-595.15" in row or "#610" in row
    assert "/api/operators" in row
    assert PAGE.search(row)
    assert "operators.yaml" in row
    assert "no live" in row.lower()


def test_the_runbook_points_to_the_page_for_operators() -> None:
    sections = _sections(RUNBOOK.read_text(encoding="utf-8"), "operator")
    assert any(PAGE.search(s) and "Operators and sources" in s for s in sections), (
        "a runbook section on operators points to the Operators and sources page"
    )


def test_the_plan_has_a_section_for_the_ticket() -> None:
    sections = _sections(PLAN.read_text(encoding="utf-8"), r"MKC-595\.15")
    assert sections, "the plan has a MKC-595.15 section"
    assert PAGE.search(sections[0])
