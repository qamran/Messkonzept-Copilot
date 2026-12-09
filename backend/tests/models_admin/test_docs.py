"""MKC-595.14 (issue #609), success criterion 6: decision 287, the runbook and the design doc
say how the "Models and prompts" page works.

Pinned (test agent):
- design doc section 18 has one row `| 287 |` naming `MKC-595.14` (or `#609`),
  `/admin/models`, the table `model_setting`, the version ids (`.db<n>` beside the file
  version) and that no live model call was made;
- the runbook has a section whose heading names "Models and prompts" and says how to change
  a model or a prompt (with a reason) and how to roll back ("Reset to default");
- the design doc outside the decision log names `/admin/models` too (the UI section).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"


def _row() -> str:
    rows = re.findall(r"^\| 287 \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, "one decision row 287"
    return rows[0]


def _section() -> str:
    text = RUNBOOK.read_text(encoding="utf-8")
    match = re.search(r"^## [^\n]*Models and prompts[^\n]*$", text, re.M)
    assert match, "the runbook has a 'Models and prompts' section"
    end = text.find("\n## ", match.end())
    return text[match.start() :] if end == -1 else text[match.start() : end]


def test_decision_287_says_how_the_page_works() -> None:
    row = _row()
    assert "MKC-595.14" in row or "#609" in row
    assert "/admin/models" in row
    assert "`model_setting`" in row
    assert ".db" in row
    assert "no live" in row.lower()


def test_the_runbook_says_how_to_change_and_roll_back() -> None:
    section = _section()
    assert "reason" in section.lower()
    assert "Reset to default" in section
    assert "model" in section.lower() and "prompt" in section.lower()


def test_the_design_doc_names_the_page_outside_the_decision_log() -> None:
    text = DESIGN.read_text(encoding="utf-8")
    before_log = text[: text.index("## 18. Decision log")]
    assert "/admin/models" in before_log


def test_decision_287_names_every_report_that_lists_prompt_versions() -> None:
    """Review FAIL of PR #611, finding 1: decision 287 (3) names each report whose calls send
    prompts, the E1 gate among them, and the harness system prompt every run sends."""
    row = _row()
    for suite in ("E1", "E2", "E3", "E4", "E6", "E7", "E8", "E9", "E1 gate"):
        assert re.search(rf"\b{suite}\b", row), suite
    assert "`extract_system`" in row


def test_the_runbook_says_what_a_report_lists() -> None:
    """Review FAIL of PR #611, finding 1: a report lists model ids and prompt versions; the
    role's model version (`<role>.db<n>`) is in the trace only."""
    section = _section()
    assert "model ids" in section
    assert "`extract_system`" in section
