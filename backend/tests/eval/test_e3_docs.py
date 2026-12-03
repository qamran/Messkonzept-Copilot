"""MKC-39 docs (AGENTS.md "Docs stay current"; coordinator ruling 4: decisions 146-148).

- The design doc's decision log (section 18) has rows 146, 147 and 148, each naming MKC-39
  (a number left unused is marked "not used").
- The runbook has a section for `mkc eval e3` (how to run it, the sets' folder, `--no-judge`).
- The backlog's MKC-39 entry names `eval/e3/`, the `e3_judge` role and MKC-365, where the live
  run, the second model's cross-check and the user's verification were moved (criterion 3).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
BACKLOG = ROOT / "docs" / "superpowers" / "plans" / "241120261500-ticket-backlog.md"


def section(text: str, heading: str) -> str:
    start = text.index(heading)
    level = heading.split(" ", 1)[0]
    end = text.find(f"\n{level} ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def test_the_decision_log_has_the_lanes_numbers() -> None:
    text = DESIGN.read_text(encoding="utf-8")
    for number in (146, 147, 148):
        rows = re.findall(rf"^\| {number} \|.*$", text, re.M)
        assert len(rows) == 1, number
        assert "MKC-39" in rows[0] or "not used" in rows[0], number
    assert any("MKC-39" in row for row in re.findall(r"^\| 14[678] \|.*$", text, re.M)), (
        "at least one of 146-148 records an MKC-39 decision"
    )


def test_the_runbook_explains_mkc_eval_e3() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    headings = [h for h in re.findall(r"^## .*$", text, re.M) if "E3" in h or "MKC-39" in h]
    assert headings, "a runbook section for E3"
    body = section(text, headings[0])
    for expected in ("mkc eval e3", "eval/e3", "--no-judge"):
        assert expected in body, expected


def test_the_backlog_entry_names_the_set_the_judge_and_mkc_365() -> None:
    body = section(BACKLOG.read_text(encoding="utf-8"), "### MKC-39:")
    for expected in ("eval/e3", "e3_judge", "MKC-365"):
        assert expected in body, expected
