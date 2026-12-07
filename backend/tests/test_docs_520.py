"""MKC-520 docs (lane G, ruling G-2), red tests for items 3 and 5.

- Item 3 (PR #517 note 5): GitHub disables a scheduled workflow in a public repository after
  60 days without repository activity ("Disabling and enabling a workflow", docs.github.com:
  "In a public repository, scheduled workflows are automatically disabled when no repository
  activity has occurred in 60 days."). The monthly restore test would then stop alerting
  without a failed run. The runbook's "Restore test (monthly, MKC-60)" section says so, cites
  GitHub's page, says how to see it (`gh workflow list --all`: the REST state
  `disabled_inactivity`) and how to re-enable it (`gh workflow enable`).
- Item 5 (PR #517 note 3): the log also prints the dump's byte size
  (`restored <n> bytes in <s> s`); the runbook's "What the log shows" paragraph and design
  row 228 name it.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
HEADING = "### Restore test (monthly, MKC-60)"


def _section() -> str:
    text = RUNBOOK.read_text(encoding="utf-8")
    assert HEADING in text, f"the runbook has no '{HEADING}' section"
    start = text.index(HEADING)
    end = text.find("\n### ", start + len(HEADING))
    return text[start:] if end == -1 else text[start:end]


def _paragraph(start: str) -> str:
    lines = [line for line in _section().splitlines() if line.startswith(start)]
    assert len(lines) == 1, f"one paragraph starting {start!r} in '{HEADING}'"
    return lines[0]


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, number
    return rows[0]


# --- item 3: a disabled schedule stops the alert silently -----------------------------------


def test_the_runbook_says_github_disables_the_schedule_after_60_days() -> None:
    section = _section()
    assert re.search(r"60 days", section), "GitHub's 60 days without repository activity"
    assert re.search(r"\bdisabled?\b", section), "say that the schedule is disabled"


def test_the_runbook_cites_githubs_page() -> None:
    assert "docs.github.com" in _section(), "cite GitHub's documentation page"


def test_the_runbook_says_how_to_see_it() -> None:
    section = _section()
    assert "gh workflow list" in section, "how to see the workflow's state"
    assert "disabled_inactivity" in section, "the state GitHub reports for it"


def test_the_runbook_says_how_to_re_enable_it() -> None:
    section = _section()
    assert re.search(r"gh workflow enable\s+restore-test", section), (
        "the command that re-enables the restore test"
    )


# --- item 5: the log's byte size --------------------------------------------------------------


def test_the_runbook_names_the_dumps_byte_size_in_the_log() -> None:
    assert "bytes" in _paragraph("**What the log shows"), (
        "the log prints 'restored <n> bytes in <s> s'"
    )


def test_row_228_names_the_dumps_byte_size_in_the_log() -> None:
    assert "bytes" in _row(228), "row 228 (5): the log shows the dump's size in bytes"
