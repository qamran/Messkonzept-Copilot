"""MKC-653: `_commit` locks the key's stored record before it compares or replaces it.

PR #650's review (finding 1): a revise that commits between `_commit`'s read of the stored
record and its flush was overwritten, and no revision row kept it (decision 139). Finding 2:
the checks before a replace and the revision row's fields had no tests.
"""

import threading
import time
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, Item, Messkonzept, MesskonzeptRevision, ReviewDecision
from mkc.gold.facts import facts_only_problems
from mkc.harness.drafts import body_hash
from tests.catalogue.bench import decide, decision_id, decision_row, records
from tests.review.desk import Desk

DATA_URI = "data:image/png;base64," + "A" * 40


def commit_record(sessions: sessionmaker[Session], decision: int) -> int:
    from mkc.harness.commit import commit_record as commit

    return commit(sessions, decision)


def _older_record(desk: Desk, concept_key: str, title: str) -> int:
    """A record of the key as an import leaves it, approved a minute before now on the
    database clock (the clock the decision's `created_at` uses)."""
    body = desk.body(title)
    with desk.sessions.begin() as session:
        record = Messkonzept(
            document_hash=desk.digest, concept_key=concept_key, body=body,
            body_hash=body_hash(body), approved_by="user_admin_1",
            approved_at=func.now() - timedelta(minutes=1),
        )  # fmt: skip
        session.add(record)
        session.flush()
        return record.id


def _approved_over_record(desk: Desk) -> tuple[int, int, int]:
    """Concept 3 approved, its key holding an older record: (draft, item, decision)."""
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    _older_record(desk, "3", "Konzept 3 (import)")
    decide(desk, draft_id)
    return draft_id, item_id, decision_id(desk.sessions, draft_id)


def _record_unchanged(sessions: sessionmaker[Session]) -> None:
    [row] = records(sessions)
    assert row.body["title"] == "Konzept 3 (import)"
    with sessions() as session:
        assert session.scalars(select(MesskonzeptRevision)).all() == []


def test_a_revise_during_the_commit_is_not_overwritten(sessions: sessionmaker[Session]) -> None:
    """Finding 1: a revise holds the record's row lock and commits a newer body while the
    commit runs. The commit waits for it, sees the newer record and refuses; the reviser's
    body stays the record."""
    desk = Desk(sessions)
    _draft_id, item_id, decided = _approved_over_record(desk)
    revised = desk.body("Konzept 3 (revised meanwhile)")
    outcome: dict[str, Any] = {}

    def commit() -> None:
        try:
            outcome["record"] = commit_record(sessions, decided)
        except ValueError as refused:
            outcome["refused"] = str(refused)

    reviser = sessions()
    reviser.begin()
    reviser.scalars(select(Messkonzept).with_for_update()).one()  # revise_record's lock
    reviser.execute(
        update(Messkonzept).values(
            body=revised, body_hash=body_hash(revised), approved_at=func.now() + timedelta(days=1)
        )
    )
    worker = threading.Thread(target=commit)
    worker.start()
    time.sleep(1.0)  # the commit reaches the record and waits on its lock
    reviser.commit()
    reviser.close()
    worker.join(timeout=30)

    assert not worker.is_alive()
    assert "newer" in outcome.get("refused", ""), outcome
    [row] = records(sessions)
    assert row.body["title"] == "Konzept 3 (revised meanwhile)"
    assert desk.item_state(item_id) == "rejected"  # MKC-654: superseded, decision 306


def test_the_revision_row_keeps_every_field_of_the_replaced_record(
    sessions: sessionmaker[Session],
) -> None:
    """Finding 2: the revision row copies the replaced record's approval, item, decision and
    commit time; the record takes the decision's approval and a new commit time."""
    desk = Desk(sessions)
    draft_id, item_id, decided = _approved_over_record(desk)
    [before] = records(sessions)

    record_id = commit_record(sessions, decided)

    with sessions() as session:
        [old] = session.scalars(select(MesskonzeptRevision)).all()
        row = session.get_one(Messkonzept, record_id)
        made = session.get_one(ReviewDecision, decided)
        assert (old.approved_by, old.approved_at, old.item_id, old.decision_id) == (
            before.approved_by, before.approved_at, None, None
        )  # fmt: skip
        assert old.committed_at == before.committed_at
        assert old.revised_by == made.decided_by
        assert (row.approved_by, row.approved_at) == (made.decided_by, made.created_at)
        assert (row.item_id, row.decision_id) == (item_id, decided)
        assert row.committed_at >= before.committed_at
        assert row.body_hash == decision_row(sessions, draft_id).body_hash


def test_a_changed_draft_body_is_not_committed_over_an_older_record(
    sessions: sessionmaker[Session],
) -> None:
    """Finding 2: the body-hash check runs before the replace."""
    desk = Desk(sessions)
    draft_id, item_id, decided = _approved_over_record(desk)
    with sessions.begin() as session:
        session.execute(
            update(Draft).where(Draft.id == draft_id).values(body=desk.body("Konzept 3 (changed)"))
        )
    with pytest.raises(ValueError, match="no longer has the body"):
        commit_record(sessions, decided)
    _record_unchanged(sessions)
    assert desk.item_state(item_id) == "approved"


def test_an_item_that_is_not_approved_is_not_committed_over_an_older_record(
    sessions: sessionmaker[Session],
) -> None:
    """Finding 2: the item-state check runs before the replace."""
    desk = Desk(sessions)
    _draft_id, item_id, decided = _approved_over_record(desk)
    with sessions.begin() as session:
        session.execute(update(Item).where(Item.id == item_id).values(state="pending_approval"))
    with pytest.raises(ValueError, match="not approved"):
        commit_record(sessions, decided)
    _record_unchanged(sessions)


def test_a_body_that_is_not_facts_only_is_not_committed_over_an_older_record(
    sessions: sessionmaker[Session],
) -> None:
    """Finding 2: the facts-only check runs before the replace."""
    desk = Desk(sessions)
    draft_id, item_id, decided = _approved_over_record(desk)
    bad = desk.body(DATA_URI)
    assert facts_only_problems(bad)
    with sessions.begin() as session:
        session.execute(update(Draft).where(Draft.id == draft_id).values(body=bad))
        session.execute(
            update(ReviewDecision)
            .where(ReviewDecision.id == decided)
            .values(body_hash=body_hash(bad))
        )
    with pytest.raises(ValueError, match="not facts only"):
        commit_record(sessions, decided)
    _record_unchanged(sessions)
    assert desk.item_state(item_id) == "approved"
