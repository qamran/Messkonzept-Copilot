"""MKC-56 docs (wave 15, lane A2, rulings A2-1, A2-4 and A2-5; AGENTS.md "Docs stay current").

- The design doc's decision log (section 18) has rows 231, 232 and 233, each naming MKC-56 or
  marked "not used"; one MKC-56 row records the licence handling.
- The runbook has a section for NEW Netz (its heading names MKC-56): the operator id
  `new-netz`, the dated URL in `operators.yaml` (a new edition changes the URL: a config change
  in a PR), and the licence handling: the PDF has no licence clause, only facts and page
  references are stored, and the PDF is fetched at runtime and never committed.
- The runbook's allow-list section names `new-netz` next to the other two operators.
- The backlog's MKC-56 entry names `new-netz` and MKC-365 (where the live extraction,
  approval, gold and evaluation moved, the issue's "Wave 15 scope" line).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
BACKLOG = ROOT / "docs" / "superpowers" / "plans" / "241120261500-ticket-backlog.md"
URL = "https://www.new-netz.de/mediathek/2025-09-10__Messkonzepte-NEW%20Netz.pdf"


def section(text: str, heading: str) -> str:
    start = text.index(heading)
    level = heading.split(" ", 1)[0]
    end = text.find(f"\n{level} ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def _rows() -> dict[int, str]:
    text = DESIGN.read_text(encoding="utf-8")
    found: dict[int, str] = {}
    for number in (231, 232, 233):
        rows = re.findall(rf"^\| {number} \|.*$", text, re.M)
        assert len(rows) == 1, f"one decision row {number}"
        found[number] = rows[0]
    return found


def test_the_decision_log_has_the_lanes_numbers() -> None:
    rows = _rows()
    for number, row in rows.items():
        assert "MKC-56" in row or "not used" in row.lower(), number
    assert any("MKC-56" in row for row in rows.values()), "at least one MKC-56 decision"


def test_a_decision_row_records_the_licence_handling() -> None:
    rows = [row for row in _rows().values() if "MKC-56" in row]
    licence = [row for row in rows if "licence" in row.lower()]
    assert licence, "an MKC-56 row on the licence handling"
    text = licence[0].lower()
    assert "no licence clause" in text
    assert "page reference" in text
    assert "never committed" in text


def test_the_runbook_has_a_new_netz_section() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    headings = [h for h in re.findall(r"^## .*$", text, re.M) if "MKC-56" in h]
    assert len(headings) == 1, "one runbook section whose heading names MKC-56"
    body = section(text, headings[0])
    for expected in ("new-netz", URL, "operators.yaml"):
        assert expected in body, expected
    lower = body.lower()
    assert "edition" in lower, "a new edition changes the dated URL"
    assert "config change" in lower, "the URL change is a config change"


def test_the_runbook_documents_the_licence_handling() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    headings = [h for h in re.findall(r"^## .*$", text, re.M) if "MKC-56" in h]
    assert headings, "a runbook section whose heading names MKC-56"
    body = section(text, headings[0]).lower()
    assert "licence" in body
    assert "no licence clause" in body
    assert "page reference" in body, "only facts and page references are stored"
    assert "never committed" in body, "the PDF is fetched at runtime, never committed"
    assert "runtime" in body


def test_the_runbook_allow_list_names_new_netz() -> None:
    body = section(RUNBOOK.read_text(encoding="utf-8"), "### The allow-list")
    for operator in ("`stromnetz-berlin`", "`sachsennetze`", "`new-netz`"):
        assert operator in body, operator


def test_the_backlog_entry_names_new_netz_and_mkc_365() -> None:
    body = section(BACKLOG.read_text(encoding="utf-8"), "### MKC-56:")
    for expected in ("new-netz", "MKC-365"):
        assert expected in body, expected
