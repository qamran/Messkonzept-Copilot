"""Catalogue export and import as JSON (MKC-30.5, feature 43, decision 104).

File: `{"records": [{document_hash, concept_key, body, approved_by, approved_at}, ...]}`,
ordered by (document hash, concept key); `approved_at` in ISO 8601 with its offset.

- **Export** writes every record. A record that is not facts only (decision 89 (4): an
  embedded image, a base64 run, a text block) stops the export: nothing is written.
- **Import** is a restore path, not a second door past the review (wave 7 ruling): every
  record must carry `approved_by` and `approved_at` (with an offset), its body must be a
  `MesskonzeptDraft` and facts only, and a key already stored (or twice in the file) with
  another body is refused. Every record is checked first; when one fails nothing is stored.
  The same key with the same body is a no-op, so a re-import changes nothing. An imported
  record gets its `body_hash` computed and has no item or decision. The body is stored as
  the file gives it (validated, not re-dumped), so a round trip is exact.
"""

from datetime import datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from mkc.db.models import Messkonzept
from mkc.extraction.draft import MesskonzeptDraft
from mkc.gold.facts import facts_only_problems
from mkc.harness.drafts import body_hash

FIELDS = ("document_hash", "concept_key", "body", "approved_by", "approved_at")


class CatalogueError(ValueError):
    """The export or the file breaks a rule; `problems` name the keys."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def _name(document_hash: Any, concept_key: Any) -> str:
    return f"{document_hash} concept {concept_key}"


def export_records(session: Session) -> dict[str, Any]:
    """Every record as the file's JSON; raises `CatalogueError` for a record not facts only."""
    rows = session.scalars(
        select(Messkonzept).order_by(Messkonzept.document_hash, Messkonzept.concept_key)
    ).all()
    problems = [
        f"{_name(row.document_hash, row.concept_key)}: {problem}"
        for row in rows
        for problem in facts_only_problems(row.body)
    ]
    if problems:
        raise CatalogueError(problems)
    return {
        "records": [
            {
                "document_hash": row.document_hash,
                "concept_key": row.concept_key,
                "body": row.body,
                "approved_by": row.approved_by,
                "approved_at": row.approved_at.isoformat(),
            }
            for row in rows
        ]
    }


def _check(index: int, entry: Any) -> tuple[list[str], dict[str, Any] | None]:
    """The problems of one record, and the row to store when there are none."""
    if not isinstance(entry, dict):
        return [f"record {index}: not an object"], None
    name = _name(entry.get("document_hash"), entry.get("concept_key"))
    problems = [f"{name}: unknown field {key}" for key in sorted(set(entry) - set(FIELDS))]
    for key in ("document_hash", "concept_key"):
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            problems.append(f"record {index} ({name}): no {key}")
    approved_by = entry.get("approved_by")
    if not isinstance(approved_by, str) or not approved_by.strip():
        problems.append(f"{name}: no approved_by")
    approved_at = None
    try:
        approved_at = datetime.fromisoformat(str(entry["approved_at"]))
        if approved_at.tzinfo is None:
            problems.append(f"{name}: approved_at has no offset")
    except (KeyError, ValueError):
        problems.append(f"{name}: approved_at is not an ISO 8601 time")
    body = entry.get("body")
    try:
        MesskonzeptDraft.model_validate(body)
    except ValidationError as error:
        problems.append(f"{name}: body is not a MesskonzeptDraft ({error.error_count()} errors)")
    problems += [f"{name}: {problem}" for problem in facts_only_problems(body)]
    if problems:
        return problems, None
    row = {
        "document_hash": entry["document_hash"],
        "concept_key": entry["concept_key"],
        "body": body,
        "body_hash": body_hash(body),
        "approved_by": approved_by,
        "approved_at": approved_at,
    }
    return [], row


def import_records(session: Session, data: Any) -> int:
    """Check every record of `data`, then store the new ones; return how many were stored.
    Raises `CatalogueError` (nothing stored) when one record fails."""
    if not isinstance(data, dict) or not isinstance(data.get("records"), list):
        raise CatalogueError(['the file is not a catalogue: {"records": [...]} expected'])
    problems: list[str] = []
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    for index, entry in enumerate(data["records"]):
        found, row = _check(index, entry)
        problems += found
        if row is None:
            continue
        key = (row["document_hash"], row["concept_key"])
        if key in rows and rows[key]["body_hash"] != row["body_hash"]:
            problems.append(f"{_name(*key)}: twice in the file with two bodies")
        rows[key] = row
    stored = {
        (r.document_hash, r.concept_key): r.body_hash
        for r in session.execute(
            select(Messkonzept.document_hash, Messkonzept.concept_key, Messkonzept.body_hash)
        )
    }
    for key, row in rows.items():
        if key in stored and stored[key] != row["body_hash"]:
            problems.append(f"{_name(*key)}: stored with another body; not replaced")
    if problems:
        raise CatalogueError(problems)
    new = [row for key, row in rows.items() if key not in stored]
    added = 0
    for row in new:  # a commit may store the same key meanwhile: then the import fails
        result = session.execute(
            insert(Messkonzept)
            .values(row)
            .on_conflict_do_nothing(constraint="uq_messkonzept_record_key")
            .returning(Messkonzept.id)
        ).scalar_one_or_none()
        if result is None:
            name = _name(row["document_hash"], row["concept_key"])
            raise CatalogueError([f"{name}: stored by another writer meanwhile"])
        added += 1
    return added
