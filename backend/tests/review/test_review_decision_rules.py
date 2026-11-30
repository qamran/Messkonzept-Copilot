"""MKC-29 (development agent): the coordinator's rulings on decisions (30.11.2026).

- Every decision is recorded in `review_decision` (migration 0016): its idempotency key
  (unique), action, reason, override reason and the reviewer's Clerk `sub`.
- Q3: an approval or edit with `validate_draft` errors (code-only rules) is refused, unless
  the reviewer overrides with `override: true` and a non-blank `override_reason`.
- Q4: the decision may carry the hash of the body the reviewer saw (`If-Match`); a save that
  changed the body meanwhile gives 409.
- Q2: older pending items of the key become `rejected` (superseded), named in the answer.
- A decision settles the item's run (`awaiting_approval -> done` once every item is decided
  for good).
- `get_decision_client` builds the client with `DecisionClient.from_settings` and gives None
  when that fails (decision 97 (3)).
"""

from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, Run
from tests.extraction.validation import LBS_NOT_PRINTED, OTHER_VALID, lbs
from tests.review.desk import ADMIN_ID, QUEUE, Desk, admin, client, decide, entries, new_key


def _rows(sessions: sessionmaker[Session]) -> list[Any]:
    from mkc.db.models import ReviewDecision

    with sessions() as session:
        return list(session.scalars(select(ReviewDecision).order_by(ReviewDecision.id)))


def test_a_decision_is_recorded_with_its_reviewer(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    key = new_key()
    response = decide(client(desk.store), draft_id, key, action="reject", reason="Z2 misread")
    assert response.status_code == 200, response.text
    [row] = _rows(sessions)
    assert (row.idempotency_key, row.draft_id, row.item_id) == (key, draft_id, item_id)
    assert (row.action, row.reason, row.decided_by) == ("reject", "Z2 misread", ADMIN_ID)
    assert row.override_reason is None


def test_the_idempotency_key_is_unique(sessions: sessionmaker[Session]) -> None:
    from mkc.db.models import ReviewDecision

    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")

    def row() -> Any:
        return ReviewDecision(
            idempotency_key="k", draft_id=draft_id, item_id=item_id, action="approve",
            request_hash="0" * 64, body_hash="0" * 64, status_code=200, response={},
            decided_by=ADMIN_ID,
        )  # fmt: skip

    with sessions.begin() as session:
        session.add(row())
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.add(row())


@pytest.mark.parametrize("action", ["approve", "edit"])
def test_validation_errors_refuse_unless_overridden(
    sessions: sessionmaker[Session], action: str
) -> None:
    desk = Desk(sessions)
    wrong = desk.body("Konzept 3", lbs=[lbs(OTHER_VALID)])
    draft_id, item_id = desk.pending("Konzept 3", body=wrong if action == "approve" else None)
    api = client(desk.store)
    extra: dict[str, Any] = {"edited": wrong} if action == "edit" else {}
    refused = decide(api, draft_id, action=action, **extra)
    assert refused.status_code == 422, refused.text
    assert LBS_NOT_PRINTED in refused.text
    for reason in (None, "  "):
        blank = decide(api, draft_id, action=action, override=True, override_reason=reason,
                       **extra)  # fmt: skip
        assert blank.status_code == 422, blank.text
    assert desk.item_state(item_id) == "pending_approval"
    assert _rows(sessions) == []
    response = decide(api, draft_id, action=action, override=True,
                      override_reason="Z2 is a drawn glyph", **extra)  # fmt: skip
    assert response.status_code == 200, response.text
    assert desk.item_state(item_id) == "approved"
    [row] = _rows(sessions)
    assert row.override_reason == "Z2 is a drawn glyph"


def test_a_body_changed_since_it_was_read_is_a_conflict(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    [entry] = entries(api.get(QUEUE, headers=admin()))
    seen = entry["body_hash"]
    with sessions.begin() as session:
        session.execute(
            update(Draft).where(Draft.id == draft_id).values(body=desk.body("Konzept 3 (new)"))
        )
    headers = admin() | {"Idempotency-Key": new_key(), "If-Match": f'"{seen}"'}
    stale = api.post(f"/api/review/{draft_id}/decision", headers=headers,
                     json={"action": "approve"})  # fmt: skip
    assert stale.status_code == 409, stale.text
    assert desk.item_state(item_id) == "pending_approval"
    [fresh] = entries(api.get(QUEUE, headers=admin()))
    assert fresh["body_hash"] != seen
    headers = admin() | {"Idempotency-Key": new_key(), "If-Match": f'"{fresh["body_hash"]}"'}
    ok = api.post(f"/api/review/{draft_id}/decision", headers=headers, json={"action": "approve"})
    assert ok.status_code == 200, ok.text


def test_older_pending_items_of_the_key_are_superseded(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, older = desk.pending("Konzept 3", concept_key="3")
    newer = desk.take_over("3", "Konzept 3 (second read)")
    response = decide(client(desk.store), draft_id, action="approve")
    assert response.status_code == 200, response.text
    assert response.json()["item_id"] == newer
    assert response.json()["superseded"] == [older]
    assert desk.item_state(older) == "rejected"
    assert desk.item_state(newer) == "approved"


def _run_state(sessions: sessionmaker[Session], run_id: int) -> str:
    with sessions() as session:
        return session.get_one(Run, run_id).state


def test_a_decision_settles_the_run(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    rejected, _ = desk.pending("Konzept A")
    approved, _ = desk.pending("Konzept B")
    api = client(desk.store)
    assert decide(api, approved, action="approve").status_code == 200
    assert _run_state(sessions, desk.run_id) == "awaiting_approval", "approved awaits a commit"
    assert decide(api, rejected, action="reject", reason="wrong").status_code == 200
    assert _run_state(sessions, desk.run_id) == "awaiting_approval"


def test_a_run_whose_items_are_all_rejected_is_done(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept A")
    assert decide(client(desk.store), draft_id, action="reject", reason="no").status_code == 200
    assert _run_state(sessions, desk.run_id) == "done"


def test_the_decision_client_comes_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.api import review
    from mkc.config import Settings
    from mkc.decision.client import DecisionClient
    from mkc.models.types import ModelError

    sentinel = object()
    monkeypatch.setattr(DecisionClient, "from_settings", classmethod(lambda cls, s: sentinel))
    assert review.get_decision_client(Settings()) is sentinel

    def broken(cls: Any, settings: Any) -> Any:
        raise ModelError("no key")

    monkeypatch.setattr(DecisionClient, "from_settings", classmethod(broken))
    assert review.get_decision_client(Settings()) is None


def test_a_save_not_yet_queued_blocks_the_decision(sessions: sessionmaker[Session]) -> None:
    """Between a later item's save and its enqueue, the draft row holds the new body while
    the queue row still points at the older item: a decision then would stamp a body the
    reviewer never saw on the wrong item, so it is refused (409) until the enqueue."""
    from mkc.harness.drafts import make_save_draft
    from mkc.harness.registry import SaveDraftArgs
    from mkc.harness.tools import ToolEnv
    from tests.extraction.diagrams import PV_PAGE, add_item, add_run

    desk = Desk(sessions)
    draft_id, older = desk.pending("Konzept 3", concept_key="3")
    with sessions.begin() as session:
        run_id = add_run(session)
        newer = add_item(session, run_id, desk.digest, desk.operator_id, PV_PAGE,
                         state="running", concept_key="3").id  # fmt: skip
    env = ToolEnv(run_id, newer, desk.digest, "3", step=1)
    make_save_draft(sessions)(SaveDraftArgs.model_validate({"draft": desk.body("Neu")}), env)
    response = decide(client(desk.store), draft_id, action="approve")
    assert response.status_code == 409, response.text
    assert desk.item_state(older) == "pending_approval"
    assert desk.draft_body(draft_id)["title"] == "Neu"
