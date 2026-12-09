"""MKC-617: each review queue entry carries `source_url`, the operator's PDF (the user,
09.12.2026: "i want to be able to open the actual document as well").

Built as the catalogue builds it (MKC-595, decision 286 (8), `mkc.extraction.sources`): the
`source_document` row whose `sha256` is the draft's document (the exact edition), else the
operator's allow-list URL, else null. The allow-list fallback and null are covered by the
catalogue's tests of the same helper; here the queue must carry the edition's URL.
"""

import pytest
from sqlalchemy.orm import Session, sessionmaker

from tests.review.desk import QUEUE, Desk, admin, client, entries, token


def test_a_queue_entry_carries_its_editions_url(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept A")
    queue = entries(client(desk.store).get(QUEUE, headers=admin()))
    [entry] = [e for e in queue if int(e["draft_id"]) == draft_id]
    assert entry["source_url"] == f"https://{desk.operator_id}.example/m.pdf"
    assert entry["page"] is not None


# --- the stored copy (the user, 09.12.2026: stored copy first, the operator's link beside it) ---


def _document(draft_id: int) -> str:
    return f"/api/review/{draft_id}/document"


def test_an_admin_gets_the_drafts_stored_pdf_inline(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept A")
    response = client(desk.store).get(_document(draft_id), headers=admin())
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert response.content == desk.pdf


def test_the_stored_pdf_is_404_for_a_missing_draft_or_an_unstored_pdf(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept A")
    api = client(desk.store)
    assert api.get(_document(draft_id + 999), headers=admin()).status_code == 404
    assert api.get(_document(draft_id), headers=admin()).status_code == 200  # the anchor
    empty = client()  # a store without the PDF
    assert empty.get(_document(draft_id), headers=admin()).status_code == 404


@pytest.mark.parametrize("role", [None, "member"])
def test_the_stored_pdf_is_admin_only(sessions: sessionmaker[Session], role: str | None) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept A")
    api = client(desk.store)
    assert (
        api.get(_document(draft_id), headers={"Authorization": f"Bearer {token(role)}"}).status_code
        == 403
    )
    assert api.get(_document(draft_id)).status_code == 401
