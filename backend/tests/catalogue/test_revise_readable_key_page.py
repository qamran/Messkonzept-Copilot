"""MKC-488 PR #509 review round 1 F1 (coordinator ruling B11; development agent's test): an
invalid imported record whose key can be read but whose stored page is wrong is fixed by
sending the right page, which the page's key fields can now enter. The server's checks stay
the guard: the kept wrong page is refused (page 99 is not in the document; pages 1 and 2 fail
`validate_draft` for concept 3), page 3 is accepted. Green before the fix (the server already
accepted the right page; only the page could not send it): a guard for the frontend change.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from tests.catalogue.revise import catalogue_rows, history, revise
from tests.review.desk import Desk, client

AT = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
STORED_HASH = "e" * 64
IF_MATCH = f'"{STORED_HASH}"'


def _imported(desk: Desk, page: int) -> int:
    """An imported record whose body is concept 3's draft at `page` plus a field the schema
    forbids (so it is invalid, its key readable)."""
    body: dict[str, Any] = desk.body("Konzept 3", source={"document": desk.digest, "page": page})
    body["legacy_note"] = "imported before MKC-30"
    with desk.sessions.begin() as session:
        row = Messkonzept(
            document_hash=desk.digest, concept_key="3", body=body, body_hash=STORED_HASH,
            approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        return row.id


@pytest.mark.parametrize("page", [99, 1, 2])
def test_a_wrong_stored_page_is_refused_and_the_right_page_revises(
    sessions: sessionmaker[Session], page: int
) -> None:
    desk = Desk(sessions)
    record_id = _imported(desk, page)
    before = catalogue_rows(sessions)
    kept = desk.body("Konzept 3", source={"document": desk.digest, "page": page})

    refused = revise(client(desk.store), record_id, kept, if_match=IF_MATCH)
    assert refused.status_code == 422, refused.text
    assert catalogue_rows(sessions) == before

    fixed = revise(client(desk.store), record_id, desk.body("Konzept 3"), if_match=IF_MATCH)
    assert fixed.status_code == 200, fixed.text
    assert fixed.json()["body"]["source"]["page"] == 3
    assert len(history(sessions, record_id)) == 1
