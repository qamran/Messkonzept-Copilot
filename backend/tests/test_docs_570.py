"""MKC-570 docs (lane G, ruling G-570-1; issue #570 scopes 4 to 6), red tests.

- AGENTS.md no longer asks for a mutation pass (decision 162 replaced) or a separate
  docs-drift pass (decision 114 replaced): every sentence that still names one says there is
  none ("no mutation pass", "no ... docs-drift pass") or points to the pre-eval hardening
  ticket (MKC-572). The review agent checks the docs against the head.
- MKC-647 (decision 303) replaced the label rule: AGENTS.md names no `full-tests` label; the
  ticket flow and the review checklist say no full-suite run is required (`backend-full`
  runs only by hand); "Tests first" names `select_tests.py` and `PRE_PR_FULL=1`.
- Design section 18 has rows 279, 280 and 281 naming MKC-570; rows 114 and 162 point to
  them. ADR 005 and the runbook describe `backend-full` and `full-tests`; the backlog has
  an MKC-570 entry.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENTS = ROOT / "AGENTS.md"
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
ADR = ROOT / "docs" / "adr" / "241120261456-adr-005-ticket-workflow.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
BACKLOG = ROOT / "docs" / "superpowers" / "plans" / "241120261500-ticket-backlog.md"


def _agents() -> str:
    return AGENTS.read_text(encoding="utf-8")


def _sentences(text: str) -> list[str]:
    return [s for line in text.splitlines() for s in re.split(r"(?<=[.;:])\s+", line)]


def _bullet(start: str) -> str:
    lines = [line for line in _agents().splitlines() if line.startswith(start)]
    assert len(lines) == 1, start
    return lines[0]


def _section(heading: str) -> str:
    text = _agents()
    start = text.index(heading)
    end = text.find("\n## ", start + 1)
    return text[start : end if end != -1 else len(text)]


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, number
    return rows[0]


# --- no mutation pass, no drift pass -----------------------------------------------------

NO_MUTATION = re.compile(r"\bno (?:separate )?mutation pass|MKC-572|hardening", re.I)


def test_agents_asks_for_no_mutation_pass() -> None:
    named = [s for s in _sentences(_agents()) if re.search(r"mutation pass", s, re.I)]
    assert named, "AGENTS.md should say there is no mutation pass in the build flow"
    assert all(NO_MUTATION.search(s) for s in named), named


def test_the_test_and_development_agents_run_no_mutation_pass() -> None:
    for start in ("- **Test agent", "- **Development agent", "- **Agents per lane:**"):
        line = _bullet(start)
        assert all(
            NO_MUTATION.search(s) for s in _sentences(line) if re.search("mutation", s, re.I)
        ), start


def test_agents_asks_for_no_docs_drift_pass() -> None:
    named = [s for s in _sentences(_agents()) if re.search(r"drift pass", s, re.I)]
    assert all(re.search(r"\bno\b", s, re.I) for s in named), named


def test_the_review_agent_checks_the_docs_against_the_head() -> None:
    assert "against the head" in _bullet("- [ ] **Docs updated:**")


# --- the label and backend-full ----------------------------------------------------------


def test_the_ticket_flow_requires_no_full_suite_run() -> None:
    flow = _section("## Ticket flow")
    assert "full-tests" not in flow and "no full-suite run" in flow and "decision 303" in flow


def test_the_review_agent_requires_green_checks_on_the_head() -> None:
    assert "green on the head" in _bullet("- **Review agent")
    proof = _bullet("- [ ] **Tests prove it:**")
    assert "head" in proof and "no full-suite run" in proof


def test_tests_first_names_the_selector_and_the_full_switch() -> None:
    section = _section("## Tests first")
    assert "select_tests.py" in section and "PRE_PR_FULL=1" in section


# --- design, ADR, runbook, backlog -------------------------------------------------------


def test_design_rows_279_to_281_exist() -> None:
    for number in (279, 280, 281):
        assert "MKC-570" in _row(number), number


def test_rows_114_and_162_point_to_the_new_rows() -> None:
    for number in (114, 162):
        assert re.search(r"\b(279|280|281)\b", _row(number)), number


def test_adr_005_and_the_runbook_describe_the_new_rules() -> None:
    for path in (ADR, RUNBOOK):
        text = path.read_text(encoding="utf-8")
        assert "backend-full" in text and "full-tests" in text, path.name
    assert "select_tests.py" in RUNBOOK.read_text(encoding="utf-8")


def test_the_backlog_has_an_mkc_570_entry() -> None:
    text = BACKLOG.read_text(encoding="utf-8")
    assert re.search(r"^### MKC-570\b", text, re.M)
