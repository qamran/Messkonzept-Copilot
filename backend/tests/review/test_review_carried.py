"""MKC-30: review findings carried from MKC-29 (coordinator rulings, wave 7).

1. `If-Match` is required on `POST /api/review/{draft_id}/decision`: without it the decision
   is refused with 428 (like a missing `Idempotency-Key`) and nothing is stored.
2. A replayed decision (the same `Idempotency-Key` and request) still settles the run, so a
   crash between the decision and `settle_run` does not leave the run unsettled.

Finding 3 (an item that crashed before its enqueue) is in `tests/catalogue/`.
"""

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import ReviewDecision, Run
from tests.review.desk import Desk, client, decide, new_key


def _run_state(sessions: sessionmaker[Session], run_id: int) -> str:
    with sessions() as session:
        return session.get_one(Run, run_id).state


def test_a_decision_without_if_match_is_refused(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)

    response = decide(api, draft_id, if_match=False, action="approve")

    assert response.status_code == 428, response.text
    assert desk.item_state(item_id) == "pending_approval"
    with sessions() as session:
        assert session.scalars(select(ReviewDecision.id)).all() == []
    # The anchor: with the body hash the reviewer saw, the same request is served.
    assert decide(api, draft_id, action="approve").status_code == 200
    assert desk.item_state(item_id) == "approved"


def test_a_replayed_decision_settles_its_run(sessions: sessionmaker[Session]) -> None:
    """The only item is rejected, so the run is `done`. A crash before `settle_run` is
    played by setting the run back to `awaiting_approval`; the client's retry with the
    same key gets the stored answer and settles the run."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    key = new_key()
    first = decide(api, draft_id, key, action="reject", reason="Z2 is misread")
    assert first.status_code == 200, first.text
    assert _run_state(sessions, desk.run_id) == "done"
    with sessions.begin() as session:
        session.execute(update(Run).where(Run.id == desk.run_id).values(state="awaiting_approval"))

    again = decide(api, draft_id, key, action="reject", reason="Z2 is misread")

    assert again.status_code == 200, again.text
    assert again.json() == first.json()
    assert desk.item_state(item_id) == "rejected"
    assert _run_state(sessions, desk.run_id) == "done"
