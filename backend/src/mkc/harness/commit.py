"""Commit on approval (MKC-30.2, feature 41, decisions 56, 99 and 102).

`commit_record` is a run-level operation (decision 53): harness code run by the worker,
never a model tool. It turns one stored approve or edit decision into one catalogue record:

- the body is the key's draft row body; its hash must still be the decision's `body_hash`
  (decision 99 (2)) and it must be facts only (decision 104), else nothing is committed
  (`CommitRefused`) and the item stays `approved`;
- the record key (document hash, concept key) is unique (decision 56); a key whose record
  was approved before this decision gets the new body in place, the older row kept as a
  revision (MKC-649, decision 304), and a record approved after it is never replaced: the
  item is superseded instead (`approved -> rejected`, its run settled, then `CommitRefused`;
  MKC-654, decision 306); a second call, a concurrent call or a call after a crash that left
  the record in returns the same id;
- the item moves `approved -> committed` and its run is settled.

It locks the key's draft row first (as `decide_draft` does), then the item, then the key's
record (MKC-653: a concurrent revise is waited for), and reads every
state inside that transaction, so two workers (or the worker and an inline CLI run) commit
one decision once.

`commit_approved` is the worker's pass (`Executor.run_once`). It needs no lease: it touches
only runs that wait for approval and items no extraction holds. In order:

1. queue the `draft_saved` items of an `awaiting_approval` run that own their key's draft
   row but have no queue row (a crash between `save_draft` and the enqueue; coordinator Q2);
2. commit every `approved` item from its latest stored approve or edit decision;
3. reject (superseded, decision 99 (6)) a `draft_saved` item of an `awaiting_approval` run
   that a later item took the draft from, once that item is decided (decision 99 (7));
4. settle every `awaiting_approval` run (a crash after a commit, before `settle_run`).

One failing step is logged and the rest of the pass goes on.
"""

import logging
from collections.abc import Callable, Iterable

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, Item, Messkonzept, MesskonzeptRevision, ReviewDecision, Run
from mkc.gold.facts import facts_only_problems
from mkc.harness.drafts import body_hash
from mkc.harness.queue import settle_run
from mkc.harness.states import ItemState, RunState, transition

log = logging.getLogger("mkc.harness.commit")

COMMITTABLE = ("approve", "edit")
"""Decision actions whose body goes into the catalogue."""

DECIDED = (ItemState.APPROVED.value, ItemState.COMMITTED.value, ItemState.REJECTED.value)
"""States of a draft owner whose key a human has decided."""


class CommitRefused(ValueError):
    """The decision can't be committed: unknown, a reject, or its body changed."""


def commit_record(sessions: sessionmaker[Session], decision_id: int) -> int:
    """Commit decision `decision_id`'s approved body; return the record id (see the module)."""
    with sessions.begin() as session:
        record_id, run_id = _commit(session, decision_id)
    with sessions.begin() as session:
        settle_run(session, run_id)
    if isinstance(record_id, str):  # superseded (decision 306): moved, settled, then refused
        raise CommitRefused(record_id)
    return record_id


def _commit(session: Session, decision_id: int) -> tuple[int | str, int]:
    """(record id, run id); a superseded item gives the refusal text in place of the id, so
    its move to `rejected` commits before `commit_record` raises it."""
    decision = session.get(ReviewDecision, decision_id)
    if decision is None:
        raise CommitRefused(f"no decision {decision_id}")
    if decision.action not in COMMITTABLE:
        raise CommitRefused(f"decision {decision_id} is a {decision.action}; nothing to commit")
    draft = session.scalars(
        select(Draft).where(Draft.id == decision.draft_id).with_for_update()
    ).one()
    item = session.scalars(select(Item).where(Item.id == decision.item_id).with_for_update()).one()
    key = (draft.document_hash, draft.concept_key)
    stored = session.scalars(  # MKC-653: locked, so a concurrent revise is waited for
        select(Messkonzept)
        .where(Messkonzept.document_hash == key[0], Messkonzept.concept_key == key[1])
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if stored is not None and stored.body_hash == decision.body_hash:
        _mark_committed(item)
        return stored.id, item.run_id
    if stored is not None and stored.approved_at >= decision.created_at:
        newer = f"concept {key[1]} has a newer record with another body (record {stored.id})"
        if item.state != ItemState.APPROVED.value:
            raise CommitRefused(newer)
        item.state = transition(ItemState.APPROVED, ItemState.REJECTED).value  # decision 306
        return (
            f"{newer}, approved {stored.approved_at.isoformat()} after decision {decision.id}"
            f" of {decision.created_at.isoformat()}: item {item.id} superseded (rejected)",
            item.run_id,
        )
    state = ItemState(item.state)
    if state is not ItemState.APPROVED:
        raise CommitRefused(f"item {item.id} is {state.value}, not approved")
    if body_hash(draft.body) != decision.body_hash:
        raise CommitRefused(
            f"draft {draft.id} no longer has the body decision {decision_id} approved"
        )
    problems = facts_only_problems(draft.body)
    if problems:  # decision 104: the decision checks it too; a record must stay exportable
        raise CommitRefused(f"draft {draft.id} is not facts only: " + "; ".join(problems))
    if stored is not None:  # MKC-649, decision 304: the later approval replaces the record
        _replace(stored, draft, decision, item, session)
        _mark_committed(item)
        return stored.id, item.run_id
    new = insert(Messkonzept).values(
        document_hash=key[0], concept_key=key[1], body=draft.body,
        body_hash=decision.body_hash, approved_by=decision.decided_by,
        approved_at=decision.created_at, item_id=item.id, decision_id=decision.id,
    )  # fmt: skip
    record_id = session.execute(
        new.on_conflict_do_nothing(constraint="uq_messkonzept_record_key").returning(Messkonzept.id)
    ).scalar_one_or_none()
    if record_id is None:  # an import stored the key meanwhile (it takes no draft lock)
        raise CommitRefused(f"concept {key[1]} was stored by another writer; not committed")
    _mark_committed(item)
    return record_id, item.run_id


def _replace(
    stored: Messkonzept, draft: Draft, decision: ReviewDecision, item: Item, session: Session
) -> None:
    """Keep the older row as a revision (decision 139), then update the record in place."""
    session.add(
        MesskonzeptRevision(
            record_id=stored.id, body=stored.body, body_hash=stored.body_hash,
            approved_by=stored.approved_by, approved_at=stored.approved_at,
            item_id=stored.item_id, decision_id=stored.decision_id,
            committed_at=stored.committed_at, revised_by=decision.decided_by,
        )
    )  # fmt: skip
    stored.body = draft.body
    stored.body_hash = decision.body_hash
    stored.approved_by = decision.decided_by
    stored.approved_at = decision.created_at
    stored.item_id = item.id
    stored.decision_id = decision.id
    stored.committed_at = func.now()


def _mark_committed(item: Item) -> None:
    if item.state == ItemState.APPROVED.value:
        item.state = transition(ItemState.APPROVED, ItemState.COMMITTED).value


# --- the worker's pass ----------------------------------------------------------------------


def commit_approved(sessions: sessionmaker[Session]) -> list[int]:
    """The worker's pass (see the module); returns the ids of the records committed or
    found by step 2."""
    _each("enqueue", _unqueued(sessions), lambda run_id: _enqueue(sessions, run_id))
    committed: list[int] = []
    _each("commit", _approved(sessions),
          lambda decision: committed.append(commit_record(sessions, decision)))  # fmt: skip
    _each("supersede", _orphans(sessions), lambda item_id: _supersede(sessions, item_id))
    _each("settle", _waiting(sessions), lambda run_id: _settle(sessions, run_id))
    return committed


def _each[T](step: str, values: Iterable[T], act: Callable[[T], object]) -> None:
    for value in values:
        try:
            act(value)
        except CommitRefused as refused:
            log.warning("commit pass, %s %s: %s", step, value, refused)
        except Exception:
            log.exception("commit pass, %s %s failed", step, value)


def _waiting(sessions: sessionmaker[Session]) -> list[int]:
    with sessions() as session:
        return list(
            session.scalars(
                select(Run.id).where(Run.state == RunState.AWAITING_APPROVAL.value).order_by(Run.id)
            )
        )


def _unqueued(sessions: sessionmaker[Session]) -> list[int]:
    """Runs awaiting approval with a `draft_saved` item that owns its key's draft row: a
    crash between the save and the enqueue (or between the enqueue and the state change)."""
    with sessions() as session:
        return list(
            session.scalars(
                select(Item.run_id)
                .join(Draft, Draft.item_id == Item.id)
                .join(Run, Run.id == Item.run_id)
                .where(
                    Item.state == ItemState.DRAFT_SAVED.value,
                    Run.state == RunState.AWAITING_APPROVAL.value,
                )
                .distinct()
                .order_by(Item.run_id)
            )
        )


def _enqueue(sessions: sessionmaker[Session], run_id: int) -> None:
    """The loop's own enqueue (`_enqueue_saved`, decision 83) on run `run_id`, fenced by the
    run row: it must still be `awaiting_approval` (no worker holds it), then settled."""
    from mkc.harness.loop import _enqueue_saved  # the loop's path, not a second one
    from mkc.harness.registry import default_registry

    def fence(session: Session) -> None:
        state = session.scalar(select(Run.state).where(Run.id == run_id).with_for_update())
        if state != RunState.AWAITING_APPROVAL.value:
            raise CommitRefused(f"run {run_id} is {state}; the pass leaves it alone")

    with sessions() as session:
        _enqueue_saved(session, default_registry(sessions=sessions), run_id, fence)
    with sessions.begin() as session:
        settle_run(session, run_id)


def _approved(sessions: sessionmaker[Session]) -> list[int]:
    """The latest approve or edit decision of every `approved` item, oldest first."""
    with sessions() as session:
        return list(
            session.scalars(
                select(func.max(ReviewDecision.id))
                .join(Item, Item.id == ReviewDecision.item_id)
                .where(
                    Item.state == ItemState.APPROVED.value,
                    ReviewDecision.action.in_(COMMITTABLE),
                )
                .group_by(ReviewDecision.item_id)
                .order_by(func.max(ReviewDecision.id))
            )
        )


def _orphans(sessions: sessionmaker[Session]) -> list[int]:
    """`draft_saved` items of `awaiting_approval` runs whose key's draft row belongs to
    another item that is decided."""
    with sessions() as session:
        owner = Item.__table__.alias("owner")
        return list(
            session.scalars(
                select(Item.id)
                .join(Run, Run.id == Item.run_id)
                .join(
                    Draft,
                    (Draft.document_hash == Item.document_hash)
                    & (Draft.concept_key == Item.concept_key),
                )
                .join(owner, owner.c.id == Draft.item_id)
                .where(
                    Item.state == ItemState.DRAFT_SAVED.value,
                    Run.state == RunState.AWAITING_APPROVAL.value,
                    Draft.item_id != Item.id,
                    owner.c.state.in_(DECIDED),
                )
                .order_by(Item.id)
            )
        )


def _supersede(sessions: sessionmaker[Session], item_id: int) -> None:
    """`draft_saved -> rejected` (superseded), checked again under the draft and item locks."""
    with sessions.begin() as session:
        document_hash, concept_key = session.execute(
            select(Item.document_hash, Item.concept_key).where(Item.id == item_id)
        ).one()
        draft = session.scalars(
            select(Draft)
            .where(Draft.document_hash == document_hash, Draft.concept_key == concept_key)
            .with_for_update()
        ).one()
        item = session.scalars(
            select(Item)
            .where(Item.id == item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        owner_state = session.scalar(select(Item.state).where(Item.id == draft.item_id))
        if (
            item.state != ItemState.DRAFT_SAVED.value
            or draft.item_id == item.id
            or owner_state not in DECIDED
        ):
            return
        item.state = transition(ItemState.DRAFT_SAVED, ItemState.REJECTED).value
        run_id = item.run_id
    with sessions.begin() as session:
        settle_run(session, run_id)


def _settle(sessions: sessionmaker[Session], run_id: int) -> None:
    with sessions.begin() as session:
        settle_run(session, run_id)
