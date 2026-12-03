"""Helpers for the MKC-288 tests: revise a committed catalogue record.

Pinned interface (the test agent's red tests; the full list is in `handoff/lane-a.md`,
section "Red tests (MKC-288)"):

- Table `messkonzept_revision` (migration `0021`, `down_revision = "0020"`, additive), model
  `mkc.db.models.MesskonzeptRevision`: one row per replaced body, written before the record
  row is updated in place (decision 56: one row per record key). Columns `id`, `record_id`
  (FK to `messkonzept.id`), the replaced row's `body`, `body_hash`, `approved_by`,
  `approved_at`, `item_id`, `decision_id`, `committed_at` (`item_id` and `decision_id`
  nullable, as on `messkonzept`), and `revised_by` (the reviser's Clerk `sub`), `revised_at`.
- `GET /api/catalogue/{record_id}` (admin only: 401 without a token, 403 without the admin
  role): `record_id`, `document_hash`, `concept_key`, `body`, `body_hash`, `approved_by`,
  `approved_at`, `history` (the earlier bodies, newest first, each with `body`, `body_hash`,
  `approved_by`, `approved_at`, `revised_by`, `revised_at`). 404 for a missing record.
- `POST /api/catalogue/{record_id}/revision`, admin only, JSON `{"body": <MesskonzeptDraft>}`,
  header `If-Match: "<body_hash>"` (the record's current hash; 428 without, 412 when stale).
  The body passes the schema (422), the facts-only rule (422) and `validate_draft`'s
  code-only rules (`DocumentOps.check_draft`; 422 naming the finding code); the PDF is read
  through `mkc.api.review.get_blob_store` (503 when it is missing). Any refusal changes
  nothing. 200 answers the detail shape above. The record's `body`, `body_hash`,
  `approved_by` (the reviser) and `approved_at` change; its id and record key do not.
"""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from mkc.extraction.draft import MesskonzeptDraft
from mkc.harness.drafts import body_hash
from tests.catalogue.bench import decide, decision_id
from tests.review.desk import Desk, token

REVISER_ID = "user_reviser_2"
"""The admin who revises; the record was approved by `tests.review.desk.ADMIN_ID`."""

REVISION_COLUMNS = {
    "id", "record_id", "body", "body_hash", "approved_by", "approved_at", "item_id",
    "decision_id", "committed_at", "revised_by", "revised_at",
}  # fmt: skip


def record_path(record_id: int) -> str:
    return f"/api/catalogue/{record_id}"


def revision_path(record_id: int) -> str:
    return f"/api/catalogue/{record_id}/revision"


def reviser(role: str | None = "admin", sub: str = REVISER_ID) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(role, sub=sub)}"}


def committed(desk: Desk, title: str = "Konzept 3", concept_key: str = "3") -> int:
    """A record committed the product's way (queued draft, approve, `commit_record`), so it
    has an item whose task names the region `validate_draft` reads. Returns its id."""
    from mkc.harness.commit import commit_record

    draft_id, _ = desk.pending(title, concept_key=concept_key)
    decide(desk, draft_id)
    return commit_record(desk.sessions, decision_id(desk.sessions, draft_id))


def row(sessions: sessionmaker[Session], record_id: int) -> dict[str, Any]:
    """The record's columns as stored."""
    with sessions() as session:
        found = session.get_one(Messkonzept, record_id)
        return {c.name: getattr(found, c.name) for c in Messkonzept.__table__.columns}


def catalogue_rows(sessions: sessionmaker[Session]) -> list[dict[str, Any]]:
    with sessions() as session:
        rows = session.scalars(select(Messkonzept).order_by(Messkonzept.id)).all()
        return [{c.name: getattr(r, c.name) for c in Messkonzept.__table__.columns} for r in rows]


def history(sessions: sessionmaker[Session], record_id: int | None = None) -> list[dict[str, Any]]:
    """The history rows (of `record_id`, or all), oldest first. Raw SQL, so a missing table
    fails the test that reads it, not the import."""
    query = "select * from messkonzept_revision"
    params: dict[str, Any] = {}
    if record_id is not None:
        query += " where record_id = :record_id"
        params["record_id"] = record_id
    with sessions() as session:
        return [dict(r._mapping) for r in session.execute(text(query + " order by id"), params)]


def revise(
    api: TestClient,
    record_id: int,
    body: dict[str, Any],
    *,
    if_match: str | bool = True,
    headers: dict[str, str] | None = None,
    sessions: sessionmaker[Session] | None = None,
) -> Any:
    """POST a revision as the reviser. `If-Match` is the record's current hash (read from
    `sessions`), a given value, or left out with `if_match=False`."""
    sent = dict(headers if headers is not None else reviser())
    if if_match is True:
        assert sessions is not None, "the current hash needs the sessions"
        sent["If-Match"] = f'"{row(sessions, record_id)["body_hash"]}"'
    elif if_match:
        sent["If-Match"] = str(if_match)
    return api.post(revision_path(record_id), headers=sent, json={"body": body})


def hash_of(body: dict[str, Any]) -> str:
    return body_hash(body)


def normal(body: dict[str, Any]) -> dict[str, Any]:
    """`body` as `MesskonzeptDraft` dumps it (defaults filled in, e.g. `formulas: []`), so the
    tests don't pin whether the route stores the request verbatim or its validated dump."""
    return MesskonzeptDraft.model_validate(body).model_dump(mode="json")
