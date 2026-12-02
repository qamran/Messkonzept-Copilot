"""MKC-37, coordinator ruling E: `mkc advisor rules sync` and the drafting run, on fakes.

- `sync` derives rows from the environment's own approved catalogue, adds the drafted rows of
  the rules file, upserts both, and keeps rows a human verified or sent to review;
- `draft_rows` drafts concept by concept and stops at the spend limit; `draft` writes the
  rows to the rules file and refuses a PDF that is not the records' document.
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

import mkc.advisor.cli as advisor_cli
from mkc.advisor.cli import draft_rows, prose_candidates, write_rules_file
from mkc.advisor.match import Concept
from mkc.advisor.rules import Rule, load_rules, load_rules_file, send_to_review
from mkc.cli import app
from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.advisor.scenarios import C1, C4, C5, CATALOGUE
from tests.advisor.test_drafting import AGREE, PAGE, PAGE_TEXT, client, drafted
from tests.advisor.test_rules_db import add_catalogue, sessions

__all__ = ["sessions"]

RUNNER = CliRunner()
AT = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def c4_prose(status: str = "machine_verified") -> Rule:
    made = draft_rows([C4], lambda _c: {PAGE: PAGE_TEXT}, client(drafted(), AGREE)[0], 1.0)
    return made.rules[0].model_copy(update={"status": status})


def test_sync_derives_and_adds_the_drafted_rows(
    sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    add_catalogue(sessions)
    rules_file = tmp_path / "rules.yaml"
    write_rules_file(rules_file, [c4_prose()])

    first = RUNNER.invoke(app, ["advisor", "rules", "sync", "--file", str(rules_file)])
    with sessions.begin() as session:
        send_to_review(session, "musterstadt-netz-4-prose", "user_admin_1", AT)
    again = RUNNER.invoke(app, ["advisor", "rules", "sync", "--file", str(rules_file)])

    assert first.exit_code == 0, first.output
    assert "9 derived, 1 drafted: 10 added, 0 replaced, 0 kept" in first.output
    assert again.exit_code == 0, again.output
    assert "0 added, 9 replaced, 1 kept" in again.output
    with sessions() as session:
        rows = {r.id: r for r in load_rules(session)}
    assert len(rows) == 10
    assert rows["musterstadt-netz-4-prose"].status == "needs_review"
    assert rows["musterstadt-netz-4"].status == "derived"


def test_sync_refuses_a_bad_rules_file(sessions: sessionmaker[Session], tmp_path: Path) -> None:
    bad = tmp_path / "rules.yaml"
    bad.write_text("rules: {}\n", encoding="utf-8")

    result = RUNNER.invoke(app, ["advisor", "rules", "sync", "--file", str(bad)])

    assert result.exit_code == 2
    with sessions() as session:
        assert load_rules(session) == []


def test_the_written_file_loads_back(tmp_path: Path) -> None:
    path = tmp_path / "rules.yaml"
    rule = c4_prose()

    write_rules_file(path, [rule])

    assert load_rules_file(path) == [rule]
    assert path.read_text(encoding="utf-8").startswith("# The advisor's drafted")


def test_prose_candidates() -> None:
    """A battery or a controllable consumer (4, 5, 6), or PV whose derived row leaves the
    feed-in open (3 and 8 inferred codes, 7 an optional Verbrauch MaLo; ruling 1)."""
    assert [c.body.number for c in prose_candidates(CATALOGUE)] == ["3", "4", "5", "6", "7", "8"]


def test_draft_rows_reports_each_concept_and_stops_at_the_limit() -> None:
    api, _model = client(drafted(), AGREE)

    run = draft_rows([C4, C5], lambda _c: {PAGE: PAGE_TEXT}, api, max_eur=1e-12)

    assert [r.concept_key for r in run.rules] == [C4.concept_key]
    assert run.stopped is True
    assert run.lines[0].startswith(f"{C4.concept_key}: machine_verified")
    assert run.lines[-1].startswith("stopped: spend")


def test_draft_rows_reports_a_failed_call_and_goes_on() -> None:
    api, _model = client(drafted(), AGREE)

    def pages(concept: Concept) -> dict[int, str]:
        if concept is C1:
            raise ValueError("no text")
        return {PAGE: PAGE_TEXT}

    run = draft_rows([C1, C4], pages, api, max_eur=1.0)

    assert run.lines[0].startswith(f"{C1.concept_key}: failed, cost unknown: ValueError")
    assert [r.concept_key for r in run.rules] == [C4.concept_key]


FAKE_PDF = b"%PDF-1.4 synthetic"
DIGEST = hashlib.sha256(FAKE_PDF).hexdigest()


def _store(sessions: sessionmaker[Session], concept: Concept, document: str) -> None:
    """As the real catalogue stores it: the hash in the record's `document_hash` column, and
    `body.source.document` holding no hash (Berlin 1 has the operator id, 11 has `unknown`)."""
    body: dict[str, Any] = concept.body.model_dump(mode="json")
    body["source"]["document"] = concept.body.operator
    with sessions.begin() as session:
        session.add(
            Messkonzept(
                document_hash=document,
                concept_key=concept.concept_key,
                body=body,
                body_hash=body_hash(body),
                approved_by="user_fixture",
                approved_at=AT,
            )
        )


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> list[list[int]]:
    """The fakes; returns the page lists the command asked for."""
    asked: list[list[int]] = []

    def pages(_pdf: bytes, numbers: list[int]) -> dict[int, str]:
        asked.append(list(numbers))
        return {PAGE: PAGE_TEXT}

    monkeypatch.setattr(advisor_cli, "make_client", lambda: client(drafted(), AGREE)[0])
    monkeypatch.setattr(advisor_cli, "fetch_pdf", lambda _operator: FAKE_PDF)
    monkeypatch.setattr(advisor_cli, "page_texts", pages)
    return asked


def test_draft_writes_the_rows(
    sessions: sessionmaker[Session], tmp_path: Path, fakes: list[list[int]]
) -> None:
    _store(sessions, C4, DIGEST)
    out = tmp_path / "rules.yaml"

    result = RUNNER.invoke(
        app, ["advisor", "rules", "draft", "--operator", "musterstadt-netz", "--out", str(out)]
    )

    assert result.exit_code == 0, result.output
    rows = load_rules_file(out)
    assert [(r.id, r.status) for r in rows] == [("musterstadt-netz-4-prose", "machine_verified")]
    assert rows[0].provenance.citation is not None
    assert rows[0].provenance.citation.document == DIGEST
    assert "total:" in result.output
    assert fakes == [[C4.body.source.page]], "only the concept's own page: the next is another's"


def test_draft_refuses_another_document(
    sessions: sessionmaker[Session], tmp_path: Path, fakes: list[list[int]]
) -> None:
    _store(sessions, C4, "e" * 64)
    out = tmp_path / "rules.yaml"

    result = RUNNER.invoke(
        app, ["advisor", "rules", "draft", "--operator", "musterstadt-netz", "--out", str(out)]
    )

    assert result.exit_code == 2
    assert not out.exists()


def test_draft_refuses_an_unknown_key(
    sessions: sessionmaker[Session], tmp_path: Path, fakes: list[list[int]]
) -> None:
    args = ["advisor", "rules", "draft", "--operator", "musterstadt-netz", "--key", "x:1"]

    result = RUNNER.invoke(app, [*args, "--out", str(tmp_path / "rules.yaml")])

    assert result.exit_code == 2


def test_draft_without_a_usable_client_exits_2(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.models.types import ModelConfigError

    def broken() -> None:
        raise ModelConfigError("mode 'replay' needs MKC_MODEL_REPLAY_DIR")

    monkeypatch.setattr(advisor_cli, "make_client", broken)
    args = ["advisor", "rules", "draft", "--operator", "musterstadt-netz"]

    result = RUNNER.invoke(app, [*args, "--out", str(tmp_path / "rules.yaml")])

    assert result.exit_code == 2
    assert "MKC_MODEL_REPLAY_DIR" in result.output
