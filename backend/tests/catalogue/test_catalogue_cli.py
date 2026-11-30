"""MKC-30 (feature 43): `mkc catalogue export|import`, the catalogue as JSON.

Pinned interface (assumptions in `handoff/lane-a.md`, "Red tests (MKC-30)"):

    mkc catalogue export --out FILE
        # {"records": [{"document_hash", "concept_key", "body", "approved_by",
        #               "approved_at"}, ...]}, ordered by (document_hash, concept_key);
        # approved_at in ISO 8601 with its offset
    mkc catalogue import FILE

Import is a restore path, not a second door past the review (coordinator ruling, decision
89 (3) and (4) as the model): every record must carry `approved_by` and `approved_at`; its
body must be a `MesskonzeptDraft` and facts only; a key already stored with another body is
refused. Every record is checked first, and when one fails nothing is stored: exit 2, the
failing keys named. A re-import changes nothing. An imported record has no item or decision.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.harness.drafts import body_hash
from tests.catalogue.bench import records
from tests.extraction.validation import draft

runner = CliRunner()
DOC_A = "sha256:" + "a" * 64
DOC_B = "sha256:" + "b" * 64
WHEN = datetime(2026, 11, 30, 18, 5, 7, tzinfo=UTC)


def body(digest: str, title: str) -> dict[str, Any]:
    return draft(digest, title=title)


def store(sessions: sessionmaker[Session], *rows: tuple[str, str, str]) -> None:
    """Records as a commit leaves them: (document hash, concept key, title)."""
    from mkc.db.models import Messkonzept

    with sessions.begin() as session:
        for digest, key, title in rows:
            payload = body(digest, title)
            session.add(
                Messkonzept(
                    document_hash=digest, concept_key=key, body=payload,
                    body_hash=body_hash(payload), approved_by="user_admin_1", approved_at=WHEN,
                )
            )  # fmt: skip


def export(tmp_path: Path, name: str = "catalogue.json") -> dict[str, Any]:
    out = tmp_path / name
    result = runner.invoke(app, ["catalogue", "export", "--out", str(out)])
    assert result.exit_code == 0, result.output
    data = json.loads(out.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and isinstance(data["records"], list), data
    return data


def write(tmp_path: Path, records_: list[dict[str, Any]], name: str = "in.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps({"records": records_}), encoding="utf-8")
    return path


def import_(path: Path) -> Any:
    return runner.invoke(app, ["catalogue", "import", str(path)])


def record(digest: str, key: str, title: str, **changes: Any) -> dict[str, Any]:
    entry = {
        "document_hash": digest,
        "concept_key": key,
        "body": body(digest, title),
        "approved_by": "user_admin_1",
        "approved_at": WHEN.isoformat(),
    }
    entry.update(changes)
    return {k: v for k, v in entry.items() if v is not None}


def keys(sessions: sessionmaker[Session]) -> list[tuple[str, str]]:
    return [(r.document_hash, r.concept_key) for r in records(sessions)]


# --- export ---------------------------------------------------------------------------------


def test_export_writes_every_record(sessions: sessionmaker[Session], tmp_path: Path) -> None:
    store(sessions, (DOC_B, "4.1", "Konzept 4.1"), (DOC_A, "3", "Konzept 3"),
          (DOC_A, "12", "Konzept 12"))  # fmt: skip
    data = export(tmp_path)
    assert [(r["document_hash"], r["concept_key"]) for r in data["records"]] == [
        (DOC_A, "12"), (DOC_A, "3"), (DOC_B, "4.1"),
    ]  # fmt: skip
    first = data["records"][0]
    assert first["body"] == body(DOC_A, "Konzept 12")
    assert first["approved_by"] == "user_admin_1"
    assert datetime.fromisoformat(first["approved_at"]) == WHEN


def test_export_refuses_a_record_that_is_not_facts_only(
    sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    """Decision 89 (4): a data URI is refused at export too; no file is written."""
    store(sessions, (DOC_A, "3", "Konzept 3"))
    export(tmp_path, "good.json")  # the anchor: a clean catalogue exports
    store(sessions, (DOC_A, "5.5", "data:image/png;base64,iVBORw0KGgo"))
    out = tmp_path / "bad.json"
    result = runner.invoke(app, ["catalogue", "export", "--out", str(out)])
    assert result.exit_code != 0, result.output
    assert "5.5" in result.output
    assert not out.exists()


# --- the round trip -------------------------------------------------------------------------


def test_export_import_round_trip(sessions: sessionmaker[Session], tmp_path: Path) -> None:
    store(sessions, (DOC_A, "3", "Konzept 3"), (DOC_B, "4.1", "Konzept 4.1"))
    before = export(tmp_path, "before.json")
    from mkc.db.models import Messkonzept

    with sessions.begin() as session:
        session.query(Messkonzept).delete()
    assert records(sessions) == []

    result = import_(tmp_path / "before.json")

    assert result.exit_code == 0, result.output
    assert export(tmp_path, "after.json") == before
    for row in records(sessions):
        assert row.body_hash == body_hash(row.body)
        assert (row.item_id, row.decision_id) == (None, None)
        assert row.approved_by == "user_admin_1"
        assert row.approved_at == WHEN


def test_a_reimport_changes_nothing(sessions: sessionmaker[Session], tmp_path: Path) -> None:
    store(sessions, (DOC_A, "3", "Konzept 3"), (DOC_B, "4.1", "Konzept 4.1"))
    export(tmp_path, "catalogue.json")
    snapshot = [(r.id, r.body, r.committed_at) for r in records(sessions)]

    for _ in range(2):
        result = import_(tmp_path / "catalogue.json")
        assert result.exit_code == 0, result.output

    assert [(r.id, r.body, r.committed_at) for r in records(sessions)] == snapshot


# --- import: all or nothing -------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        pytest.param({"approved_by": None}, id="no-approved-by"),
        pytest.param({"approved_by": "  "}, id="blank-approved-by"),
        pytest.param({"approved_at": None}, id="no-approved-at"),
        pytest.param({"approved_at": "yesterday"}, id="approved-at-not-a-time"),
        pytest.param({"body": {"title": "no meters"}}, id="not-a-draft"),
        pytest.param(
            {"body": draft(DOC_A, title="data:image/png;base64,iVBORw0KGgo")}, id="data-uri"
        ),
        pytest.param({"body": draft(DOC_A, title="A" * 2_100)}, id="huge-text"),
    ],
)
def test_import_refuses_the_whole_file_when_one_record_fails(
    sessions: sessionmaker[Session], tmp_path: Path, bad: dict[str, Any]
) -> None:
    good = record(DOC_A, "3", "Konzept 3")
    wrong = record(DOC_B, "9.9", "Konzept 9.9", **bad)
    result = import_(write(tmp_path, [good, wrong]))
    assert result.exit_code == 2, result.output
    assert "9.9" in result.output, "the failing key is named"
    assert records(sessions) == [], "nothing stored"
    # The anchor: the good record alone is imported.
    assert import_(write(tmp_path, [good], "good.json")).exit_code == 0
    assert keys(sessions) == [(DOC_A, "3")]


def test_import_refuses_a_key_stored_with_another_body(
    sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    store(sessions, (DOC_A, "3.7", "Konzept 3"))
    other = record(DOC_A, "3.7", "Konzept 3 (another body)")
    new = record(DOC_B, "4.1", "Konzept 4.1")
    result = import_(write(tmp_path, [new, other]))
    assert result.exit_code == 2, result.output
    assert "3.7" in result.output
    [row] = records(sessions)
    assert row.body == body(DOC_A, "Konzept 3"), "the stored body is kept"
    # The anchor: the same body again is a no-op, and the new record goes in.
    same = record(DOC_A, "3.7", "Konzept 3")
    assert import_(write(tmp_path, [same, new], "same.json")).exit_code == 0
    assert keys(sessions) == [(DOC_A, "3.7"), (DOC_B, "4.1")]


def test_import_refuses_a_file_that_is_not_a_catalogue(
    sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    assert import_(path).exit_code == 2
    assert records(sessions) == []
    good = write(tmp_path, [record(DOC_A, "3", "Konzept 3")], "good.json")
    assert import_(good).exit_code == 0  # the anchor
