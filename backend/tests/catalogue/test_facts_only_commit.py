"""MKC-30 (coordinator ruling, decision 104): the facts-only rule (decision 89 (4)) at both
ends of the commit path, so one approved text block can't make every later export fail.

- The decision refuses an approve or an edit whose body is not facts only: 422 with the
  rule named, nothing stored, the item still `pending_approval`.
- `commit_record` checks it again: it raises, stores nothing and leaves the item
  `approved`; the worker's pass logs it and goes on with the next decision.
"""

from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, ReviewDecision
from mkc.harness.drafts import DecisionRefused, body_hash
from tests.catalogue.bench import decide, decision_id, records
from tests.review.desk import Desk

DATA_URI = "data:image/png;base64,iVBORw0KGgo"


def test_an_approval_of_a_body_that_is_not_facts_only_is_refused(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending(body=desk.body(DATA_URI), concept_key="3")
    with pytest.raises(DecisionRefused) as refused:
        decide(desk, draft_id)
    assert refused.value.status == 422
    assert "data URI" in str(refused.value.detail)
    assert desk.item_state(item_id) == "pending_approval"
    with sessions() as session:
        assert session.query(ReviewDecision).count() == 0


@pytest.mark.parametrize("bad", [DATA_URI, "A" * 2_100], ids=["data-uri", "text-block"])
def test_an_edit_to_a_body_that_is_not_facts_only_is_refused(
    sessions: sessionmaker[Session], bad: str
) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    with pytest.raises(DecisionRefused) as refused:
        decide(desk, draft_id, "edit", edited=desk.body(bad))
    assert refused.value.status == 422
    assert "not facts only" in str(refused.value.detail)
    assert desk.item_state(item_id) == "pending_approval"
    # The anchor: a clean edit is taken.
    assert decide(desk, draft_id, "edit", edited=desk.body("Konzept 3 (edited)"))["state"] == (
        "approved"
    )


def _approved_with(sessions: sessionmaker[Session], desk: Desk, key: str, body: Any) -> int:
    """An approved decision whose stored body (and hash) is `body`, as if it had slipped
    past the decision's check."""
    draft_id, _ = desk.pending(f"Konzept {key}", concept_key=key)
    decide(desk, draft_id)
    stored = decision_id(sessions, draft_id)
    with sessions.begin() as session:
        session.execute(update(Draft).where(Draft.id == draft_id).values(body=body))
        session.execute(
            update(ReviewDecision)
            .where(ReviewDecision.id == stored)
            .values(body_hash=body_hash(body))
        )
    return stored


def test_commit_record_refuses_a_body_that_is_not_facts_only(
    sessions: sessionmaker[Session],
) -> None:
    from mkc.harness.commit import commit_approved, commit_record

    desk = Desk(sessions)
    bad = _approved_with(sessions, desk, "3", desk.body(DATA_URI))
    good_draft, good_item = desk.pending("Konzept 12", concept_key="12")
    decide(desk, good_draft)

    with pytest.raises(ValueError, match="not facts only"):
        commit_record(sessions, bad)
    assert records(sessions) == []

    commit_approved(sessions)  # logs the bad one and commits the good one

    [record] = records(sessions)
    assert record.concept_key == "12"
    assert desk.item_state(good_item) == "committed"
    with sessions() as session:
        item = session.get_one(ReviewDecision, bad).item_id
    assert desk.item_state(item) == "approved"
