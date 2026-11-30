"""MKC-29: decisions against the save path (decision 83 (7), decision 85, MKC-23 survivors D4
and D5, MKC-25 survivor D6).

- A later save of a key moves the draft and its one queue row to the newest item; the older
  item stays `pending_approval` with no draft of its own. A decision settles every pending
  item of the key, so none is left waiting forever.
- A rejected draft that is saved again keeps its old queue row; it must be listed and
  decidable again (a reject is not a lock, decision 83 (4)).
- The save-versus-decision race: a decision takes the key's draft row `FOR UPDATE`, so it
  waits while a save holds it (two sessions at once).
"""

import threading
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Approval, Draft
from tests.review.desk import DECIDED, QUEUE, Desk, admin, client, decide, entries, queued_ids


def test_approve_settles_every_pending_item_of_the_key(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, older = desk.pending("Konzept 3", concept_key="3")
    newer = desk.take_over("3", "Konzept 3 (second read)")
    assert desk.key_states("3") == ["pending_approval", "pending_approval"]
    response = decide(client(desk.store), draft_id, action="approve")
    assert response.status_code == 200, response.text
    assert desk.item_state(newer) in DECIDED, "the item that owns the draft is approved"
    assert "pending_approval" not in desk.key_states("3"), desk.key_states("3")
    assert older != newer


def test_reject_settles_every_pending_item_of_the_key(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3", concept_key="3")
    newer = desk.take_over("3", "Konzept 3 (second read)")
    response = decide(client(desk.store), draft_id, action="reject", reason="Z2 is misread")
    assert response.status_code == 200, response.text
    assert desk.item_state(newer) == "rejected"
    assert "pending_approval" not in desk.key_states("3"), desk.key_states("3")


def test_a_rejected_draft_saved_again_is_queued_and_decidable(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3", concept_key="3")
    api = client(desk.store)
    assert decide(api, draft_id, action="reject", reason="Z2 is misread").status_code == 200
    assert queued_ids(api) == []
    again = desk.take_over("3", "Konzept 3 (after the reject)")
    with sessions() as session:
        rows = session.scalars(select(Approval).where(Approval.draft_id == draft_id)).all()
        assert [r.item_id for r in rows] == [again], "the old queue row, pointing at the new item"
    assert queued_ids(api) == [draft_id]
    items = entries(api.get(QUEUE, headers=admin()))
    assert items[0]["body"]["title"] == "Konzept 3 (after the reject)"
    response = decide(api, draft_id, action="approve")
    assert response.status_code == 200, response.text
    assert desk.item_state(again) in DECIDED


def test_a_decision_waits_for_a_save_that_holds_the_draft(
    sessions: sessionmaker[Session],
) -> None:
    """Two sessions: a save holds the key's draft row (`FOR UPDATE`, as `save_draft` does)
    and writes a new body; the decision must not finish before the save commits."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3", concept_key="3")
    api = client(desk.store)
    answer: dict[str, Any] = {}

    def post() -> None:
        answer["response"] = decide(api, draft_id, action="approve")

    save = sessions()
    worker = threading.Thread(target=post, daemon=True)
    try:
        save.execute(select(Draft.id).where(Draft.id == draft_id).with_for_update())
        save.execute(
            update(Draft).where(Draft.id == draft_id).values(body=desk.body("Konzept 3 (saved)"))
        )
        worker.start()
        worker.join(timeout=2.0)
        waited = worker.is_alive()
        save.commit()
    finally:
        save.close()
    worker.join(timeout=30.0)
    assert not worker.is_alive(), "the decision never finished"
    assert answer["response"].status_code in {200, 409}, answer["response"].text
    assert waited, "the decision did not wait for the save's lock on the draft row"
