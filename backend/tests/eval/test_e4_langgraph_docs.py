"""MKC-55 (criterion 3; rulings A-55-2 and A-55-5): the docs record the LangGraph port.
Tier A: no package needed. Keyed on words, not on sentences.

- ADR 001 gains a findings section from the build: its heading names "Findings" and MKC-55,
  and it covers the graph's structure, the checkpointer, the lines of code and what the
  harness does that the graph needs extra code for; the measured comparison follows after
  MKC-365.
- ADR 001 no longer says LangGraph is not used without naming the arm.
- Rows 246-248 (lane A's block) each name MKC-55 or say "not used", at least one MKC-55.
- A runbook paragraph names the extra `langgraph-arm` and `--langgraph`.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ADR = ROOT / "docs" / "adr" / "241120261430-adr-001-harness.md"
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"


def _findings() -> str:
    """The ADR's section (a `##` or `###` heading and its body) whose heading names
    "Findings" and MKC-55."""
    text = ADR.read_text(encoding="utf-8")
    parts = re.split(r"^(#{2,3} .*)$", text, flags=re.M)
    sections = [
        heading + body
        for heading, body in zip(parts[1::2], parts[2::2], strict=True)
        if "Findings" in heading and "MKC-55" in heading
    ]
    assert len(sections) == 1, "ADR 001 needs one section headed 'Findings ... (MKC-55)'"
    return sections[0]


def test_adr_001_has_the_findings_of_the_port() -> None:
    section = _findings()
    assert re.search(r"\bcheckpointer\b", section, re.I), "the checkpointer"
    assert re.search(r"\bnodes?\b", section) and re.search(r"\bedges?\b", section), (
        "the graph's structure (its nodes and edges)"
    )
    assert re.search(r"\b\d+ lines\b", section), "the lines of code, as a number"
    assert re.search(r"\bextra code\b", section, re.I), (
        "what the graph needs extra code for (what the harness does that LangGraph lacks)"
    )
    assert "MKC-365" in section, "the measured comparison follows after MKC-365"
    assert "langgraph-arm" in section, "the optional extra"


def test_adr_001_names_the_arm_where_it_said_langgraph_is_not_used() -> None:
    text = ADR.read_text(encoding="utf-8")
    for line in text.splitlines():
        if "Not used" in line and "LangGraph" in line:
            assert "MKC-55" in line, line


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, f"one row {number} in the decision log"
    return rows[0]


def test_the_lanes_decision_rows() -> None:
    rows = [_row(n) for n in (246, 247, 248)]
    for row in rows:
        assert "MKC-55" in row or "not used" in row.lower(), row
    assert any("MKC-55" in row for row in rows), "at least one of 246-248 records MKC-55"


def test_the_runbook_says_how_to_run_the_arm() -> None:
    paragraphs = re.split(r"\n\s*\n", RUNBOOK.read_text(encoding="utf-8"))
    found = [p for p in paragraphs if "langgraph-arm" in p and "--langgraph" in p]
    assert found, "a runbook paragraph names the extra `langgraph-arm` and `--langgraph`"
