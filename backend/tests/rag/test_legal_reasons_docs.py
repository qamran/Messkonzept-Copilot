"""MKC-367 (PR #358 review note 4): the docs say which model calls the legal reasons make,
and the deadline setting is documented.

The legal reasons make one query embedding plus up to three guard decisions (the injection
guard, on the `llm` backend); the docs said "no model call". Each check reads only the
legal-reasons part of its doc: "ask why"'s "nothing relevant: no model call" stays true.

Pinned: `Settings.legal_reasons_deadline_seconds` (`MKC_LEGAL_REASONS_DEADLINE_SECONDS`), a
float above 0, default a few seconds; decision 135 names it; the status doc has the section
`## Legal reasons deadline (MKC-367)`.
"""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from mkc.config import Settings

ROOT = Path(__file__).resolve().parents[3]
STATUS = ROOT / "docs" / "241120261430-project-status.md"
ADR = ROOT / "docs" / "adr" / "241120261441-adr-004-rag-and-decision-layer.md"
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
BACKLOG = ROOT / "docs" / "superpowers" / "plans" / "241120261500-ticket-backlog.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
ENV_EXAMPLE = ROOT / ".env.example"
ENV = "MKC_LEGAL_REASONS_DEADLINE_SECONDS"
FIELD = "legal_reasons_deadline_seconds"
SECTION = "## Legal reasons deadline (MKC-367)"


def names_the_calls(text: str, where: str) -> None:
    """The calls are named, and no line says "no model call" (a spend line may: the status
    doc writes "Spend: none (no model call)" for a ticket that spent nothing)."""
    for line in text.splitlines():
        if "spend" not in line.lower():
            assert "no model call" not in line.lower(), f"{where} still says no model call"
    assert re.search(r"query embedding", text, re.I), f"{where}: the query embedding"
    assert re.search(r"guard decisions?", text, re.I), f"{where}: the guard decisions"
    assert re.search(r"\bllm\b", text), f"{where}: the `llm` backend"


def section(text: str, heading: str) -> str:
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


# --- the setting ----------------------------------------------------------------------------


def test_the_deadline_setting_defaults_to_a_few_seconds() -> None:
    default = Settings.model_fields[FIELD].default
    assert isinstance(default, float)
    assert 0 < default <= 10


def test_the_deadline_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV, "1.5")
    assert getattr(Settings(), FIELD) == 1.5


@pytest.mark.parametrize("value", ["0", "-1"])
def test_a_deadline_of_zero_or_less_is_refused(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv(ENV, value)
    with pytest.raises(ValidationError):
        Settings()


def test_env_example_lists_the_deadline() -> None:
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    assert re.search(rf"^{ENV}=", text, re.M), f"{ENV}= in .env.example"
    block = text[: text.index(f"{ENV}=")]
    assert "MKC-367" in block[block.rfind("\n\n") :], "the block's comment names MKC-367"


def test_the_runbook_names_the_deadline() -> None:
    assert ENV in RUNBOOK.read_text(encoding="utf-8")


# --- which model calls ----------------------------------------------------------------------


def test_answer_docstring_names_the_calls_of_the_legal_reasons() -> None:
    import mkc.rag.answer

    doc = mkc.rag.answer.__doc__ or ""
    paragraphs = [p for p in doc.split("\n\n") if "find_legal_reasons" in p]
    assert len(paragraphs) == 1, "one paragraph on `find_legal_reasons`"
    names_the_calls(paragraphs[0], "answer.py")
    assert ENV in paragraphs[0], "the paragraph names the deadline setting"


def test_advisor_api_docstring_names_the_legal_reasons() -> None:
    import mkc.advisor.api

    doc = mkc.advisor.api.__doc__ or ""
    assert "legal reasons" in doc.lower()
    assert "calls no model" not in doc, "the recommend route's legal reasons call models"
    assert re.search(r"query embedding", doc, re.I)
    assert re.search(r"guard decisions?", doc, re.I)


def test_adr_004_names_the_calls_of_the_legal_reasons() -> None:
    text = ADR.read_text(encoding="utf-8")
    bullets = [line for line in text.splitlines() if line.startswith("- **Legal reasons")]
    assert bullets, "ADR 004's MKC-51 amendment has a legal-reasons bullet"
    for bullet in bullets:
        names_the_calls(bullet, "ADR 004")


def _decision(number: int) -> str:
    text = DESIGN.read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith(f"| {number} |")]
    assert len(rows) == 1, f"one row for decision {number}"
    return rows[0]


def test_decision_128_4_names_the_calls() -> None:
    row = _decision(128)
    part = row[row.index("(4)") :]
    end = part.find("(5)")
    part = part[: end if end != -1 else part.rindex(" | ")]
    names_the_calls(part, "decision 128 (4)")


def test_decision_135_records_the_deadline() -> None:
    row = _decision(135)
    assert "MKC-367" in row
    assert ENV in row
    assert "unavailable" in row


def test_the_status_doc_no_longer_says_the_legal_reasons_make_no_model_call() -> None:
    """The MKC-51 line of the wave 9 list said "(`legal_reasons`, no model call)"."""
    text = STATUS.read_text(encoding="utf-8")
    (line,) = [line for line in text.splitlines() if line.startswith("- **MKC-51 done**")]
    assert "no model call" not in line.lower(), line[:120]


def test_the_status_doc_has_the_deadline_section() -> None:
    text = STATUS.read_text(encoding="utf-8")
    assert SECTION in text
    body = section(text, SECTION)
    names_the_calls(body, "the status section")
    for expected in (ENV, "unavailable", "MKC-367"):
        assert expected in body, expected


def test_the_backlog_no_longer_prints_the_old_produces_line() -> None:
    text = BACKLOG.read_text(encoding="utf-8")
    start = text.index("### MKC-51:")
    end = text.find("\n### ", start + 1)
    entry = text[start:end]
    assert "As built" in entry
    for line in entry.splitlines():
        assert not ("Produces" in line and "recommendation_id" in line), line
