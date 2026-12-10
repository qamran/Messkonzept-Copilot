"""MKC-667, decision 319 (issue #667; the Fable ruling 1, rule 3): a reviewer's edit in the
queue stores the draft row's document hash as the body's `source.document`, whatever the
form sent; the answer's `body_hash` is the hash of the body stored.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-v-next.md`):
`decide_draft` on action `edit` (through `POST /api/review/{draft_id}/decision`, the review
desk of MKC-29) with an edited body whose `source.document` is a placeholder (`"dummy"`) or
another document's hash: 200, the stored `draft.body["source"]` is
`{"document": <the draft row's document_hash>, "page": <the page sent>}`, and the answer's
`body_hash` equals `body_hash(<the stored body>)`. Only a wrong value is pinned: the API's
schema check of a body without the field is not part of this ticket.
"""

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.drafts import body_hash
from tests.extraction.diagrams import PV_PAGE
from tests.review.desk import Desk, client, decide


@pytest.mark.parametrize("sent", ["dummy", "sha256:" + "0" * 64], ids=["dummy", "other-hash"])
def test_an_edit_stores_the_draft_rows_document_hash(
    sessions: sessionmaker[Session], sent: str
) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    edited = desk.body("Konzept 3 (corrected title)", source={"document": sent, "page": PV_PAGE})
    response = decide(client(desk.store), draft_id, action="edit", edited=edited)
    assert response.status_code == 200, response.text
    stored = desk.draft_body(draft_id)
    assert stored["source"] == {"document": desk.digest, "page": PV_PAGE}
    assert stored["title"] == "Konzept 3 (corrected title)", "the rest of the edit stays"
    assert response.json()["body_hash"] == body_hash(stored)
