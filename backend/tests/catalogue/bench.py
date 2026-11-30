"""Helpers for the MKC-30 tests: decisions on the review desk, and the catalogue's rows.

Pinned interface (assumptions in `handoff/lane-a.md`, section "Red tests (MKC-30)"):

- `mkc.db.models.Messkonzept`, table `messkonzept` (migration `0017`): one approved record
  per (document_hash, concept_key), unique; `body` (the approved `MesskonzeptDraft` JSON),
  `body_hash` (`mkc.harness.drafts.body_hash` of it), `approved_by`, `approved_at`,
  `item_id` and `decision_id` (null for an imported record), `committed_at`.
- `mkc.harness.commit.commit_record(sessions, decision_id) -> int`: the record's id; one
  record per key, however often or however concurrently it runs; refuses a reject with a
  `ValueError`. It commits its own transactions.
- `mkc.harness.commit.commit_approved(sessions)`: the worker's pass: commits every approved
  decision not committed yet and settles the runs it leaves.
"""

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, ReviewDecision, Run
from mkc.harness.drafts import Decision, body_hash, decide_draft
from mkc.harness.tools import ToolEnv
from tests.review.desk import ADMIN_ID, Desk, new_key


def no_findings(_body: dict[str, Any], _env: ToolEnv) -> dict[str, Any]:
    """`validate_draft`'s code-only rules, finding nothing (the desk's drafts are correct)."""
    return {"errors": [], "warnings": []}


def current_hash(desk: Desk, draft_id: int) -> str:
    return body_hash(desk.draft_body(draft_id))


def decide(
    desk: Desk,
    draft_id: int,
    action: str = "approve",
    *,
    key: str | None = None,
    edited: dict[str, Any] | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    """One decision through `decide_draft`, with the body hash the reviewer saw."""
    decision = Decision(
        draft_id=draft_id,
        action=action,  # type: ignore[arg-type]
        idempotency_key=key or new_key(),
        decided_by=ADMIN_ID,
        reason=reason or ("misread" if action == "reject" else None),
        edited=edited,
        if_match=current_hash(desk, draft_id),
    )
    return decide_draft(desk.sessions, decision, no_findings)


def decision_id(sessions: sessionmaker[Session], draft_id: int) -> int:
    """The id of the draft's (one) stored decision."""
    with sessions() as session:
        return session.scalars(
            select(ReviewDecision.id).where(ReviewDecision.draft_id == draft_id)
        ).one()


def decision_row(sessions: sessionmaker[Session], draft_id: int) -> ReviewDecision:
    with sessions() as session:
        row = session.scalars(
            select(ReviewDecision).where(ReviewDecision.draft_id == draft_id)
        ).one()
        session.expunge(row)
        return row


def records(sessions: sessionmaker[Session]) -> list[Any]:
    """Every catalogue record, by id."""
    from mkc.db.models import Messkonzept

    with sessions() as session:
        rows = list(session.scalars(select(Messkonzept).order_by(Messkonzept.id)))
        for row in rows:
            session.expunge(row)
        return rows


def run_state(sessions: sessionmaker[Session], run_id: int) -> str:
    with sessions() as session:
        return session.get_one(Run, run_id).state


def set_state(sessions: sessionmaker[Session], *, item: int | None = None,
              run: int | None = None, state: str) -> None:  # fmt: skip
    """Write a state as a crash leaves it (outside `transition`, on purpose)."""
    with sessions.begin() as session:
        if item is not None:
            session.execute(update(Item).where(Item.id == item).values(state=state))
        if run is not None:
            session.execute(update(Run).where(Run.id == run).values(state=state))
