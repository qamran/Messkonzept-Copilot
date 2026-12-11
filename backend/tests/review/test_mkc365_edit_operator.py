"""MKC-365.2, decision 327: a reviewer's edit in the queue stores the item's operator (the
document row's) as the body's `operator`, as it stores `source.document` (decision 319).

Pinned interface (lane E, 11.12.2026): `decide_draft` on action `edit` (through
`POST /api/review/{draft_id}/decision`) with an edited body whose `operator` is the
operator's title ("Stromnetz Berlin"): 200, the stored `draft.body["operator"]` is the
document row's operator id, and the answer's `body_hash` is the hash of the stored body.
"""

from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.drafts import body_hash
from tests.review.desk import Desk, client, decide


def test_an_edit_stores_the_items_operator(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    edited = desk.body("Konzept 3 (corrected title)", operator="Stromnetz Berlin")
    response = decide(client(desk.store), draft_id, action="edit", edited=edited)
    assert response.status_code == 200, response.text
    stored = desk.draft_body(draft_id)
    assert stored["operator"] == desk.operator_id
    assert stored["title"] == "Konzept 3 (corrected title)", "the rest of the edit stays"
    assert response.json()["body_hash"] == body_hash(stored)
