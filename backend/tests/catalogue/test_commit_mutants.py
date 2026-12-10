"""MKC-30 mutation pass (test agent, 30.11.2026): tests that kill the survivors classed G.

Each test names the mutant it kills (`handoff/lane-a.md`, "Mutation pass (MKC-30)"). All are
green on the code at `741c7a1`.
"""

from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Approval, Draft, Item, Run
from tests.catalogue.bench import decide, decision_id, decision_row, records, run_state, set_state
from tests.extraction.diagrams import PV_PAGE, add_item
from tests.review import desk as http
from tests.review.desk import Desk, new_key


def commit_record(sessions: sessionmaker[Session], decision: int) -> int:
    from mkc.harness.commit import commit_record as commit

    return commit(sessions, decision)


def commit_approved(sessions: sessionmaker[Session]) -> Any:
    from mkc.harness.commit import commit_approved as commit

    return commit(sessions)


def test_an_unknown_decision_is_refused(sessions: sessionmaker[Session]) -> None:
    """C2: an unknown decision id is a `CommitRefused` (a `ValueError`), not an
    `AttributeError` on None."""
    with pytest.raises(ValueError, match="no decision"):
        commit_record(sessions, 4711)


def _store_record(desk: Desk, concept_key: str, title: str, *, later: bool = False) -> None:
    """A record of the key as an import leaves it (no item, no decision); `later` stamps its
    approval a day ahead, after any decision the test makes."""
    from datetime import UTC, datetime, timedelta

    from mkc.db.models import Messkonzept
    from mkc.harness.drafts import body_hash

    body = desk.body(title)
    when = datetime.now(UTC) + (timedelta(days=1) if later else timedelta())
    with desk.sessions.begin() as session:
        session.add(Messkonzept(document_hash=desk.digest, concept_key=concept_key, body=body,
                                body_hash=body_hash(body), approved_by="user_admin_1",
                                approved_at=when))  # fmt: skip


def test_a_newer_approval_replaces_the_keys_older_record_as_a_revision(
    sessions: sessionmaker[Session],
) -> None:
    """C5b (MKC-649, decision 304): the key already has an older record (an import) with
    another body: the approval replaces it in place, the old row is kept as a revision by the
    decider, and the item is `committed`."""
    from mkc.db.models import MesskonzeptRevision

    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    _store_record(desk, "3", "Konzept 3 (restored, another body)")
    decide(desk, draft_id)
    record_id = commit_record(sessions, decision_id(sessions, draft_id))
    assert desk.item_state(item_id) == "committed"
    [row] = records(sessions)
    assert row.id == record_id
    assert row.body["title"] == "Konzept 3"
    assert row.item_id == item_id and row.decision_id == decision_id(sessions, draft_id)
    with sessions() as session:
        [old] = session.scalars(select(MesskonzeptRevision)).all()
        assert old.record_id == record_id
        assert old.body["title"] == "Konzept 3 (restored, another body)"
        assert old.revised_by == row.approved_by


def test_an_approval_older_than_the_keys_record_is_not_committed_over(
    sessions: sessionmaker[Session],
) -> None:
    """C5c (MKC-649; MKC-654, decision 306): a record approved after the decision (a later
    revision) is never replaced by the older decision. The item is superseded (`approved ->
    rejected`), the run settles, and the approve stays in `review_decision`."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    _store_record(desk, "3", "Konzept 3 (revised later)", later=True)
    decide(desk, draft_id)
    with pytest.raises(ValueError, match="newer"):
        commit_record(sessions, decision_id(sessions, draft_id))
    assert desk.item_state(item_id) == "rejected"
    assert records(sessions)[0].body["title"] == "Konzept 3 (revised later)"
    assert decision_row(sessions, draft_id).action == "approve"
    assert run_state(sessions, desk.run_id) == "done"


def test_the_pass_supersedes_an_approval_behind_a_newer_record_once(
    sessions: sessionmaker[Session], caplog: pytest.LogCaptureFixture
) -> None:
    """MKC-654 (decision 306): the worker's pass moves the item once and logs it once; the
    next pass has nothing left to do for it."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    _store_record(desk, "3", "Konzept 3 (revised later)", later=True)
    decide(desk, draft_id)
    with caplog.at_level("WARNING", logger="mkc.harness.commit"):
        assert commit_approved(sessions) == []
        commit_approved(sessions)
    assert desk.item_state(item_id) == "rejected"
    assert sum("newer" in r.getMessage() for r in caplog.records) == 1
    assert run_state(sessions, desk.run_id) == "done"


def test_a_reject_is_refused_even_when_the_key_has_its_body(
    sessions: sessionmaker[Session],
) -> None:
    """C1: a reject decision is refused as a reject, also when a record of the key with the
    same body exists (the stored-record branch must not answer it)."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    _store_record(desk, "3", "Konzept 3")
    decide(desk, draft_id, "reject")
    with pytest.raises(ValueError, match="reject"):
        commit_record(sessions, decision_id(sessions, draft_id))
    assert desk.item_state(item_id) == "rejected"


def test_an_error_in_one_step_does_not_stop_the_pass(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    """C21: any error in a step is logged and the pass goes on (here the enqueue step fails
    for every run; the approval is still committed)."""
    from mkc.harness import commit

    def broken(_sessions: Any, _run_id: int) -> None:
        raise RuntimeError("the enqueue broke")

    monkeypatch.setattr(commit, "_enqueue", broken)
    desk = Desk(sessions)
    _unqueued(desk, "12")
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)
    commit_approved(sessions)
    assert desk.item_state(item_id) == "committed"


def _unqueued(desk: Desk, concept_key: str) -> int:
    """An item that saved the key's draft and crashed before its enqueue: `draft_saved`,
    owning the draft row, with no queue row (coordinator Q2)."""
    with desk.sessions.begin() as session:
        item = add_item(session, desk.run_id, desk.digest, desk.operator_id, PV_PAGE,
                        state="draft_saved", concept_key=concept_key)  # fmt: skip
        session.add(Draft(document_hash=desk.digest, concept_key=concept_key, item_id=item.id,
                          body=desk.body(f"Konzept {concept_key}")))  # fmt: skip
        return item.id


def test_the_pass_queues_a_draft_its_item_never_queued(sessions: sessionmaker[Session]) -> None:
    """C17: step 1 of the pass runs the enqueue the crash cut off; the item becomes
    `pending_approval` with its one queue row, and its run keeps waiting for the review."""
    desk = Desk(sessions)
    item_id = _unqueued(desk, "3")
    commit_approved(sessions)
    assert desk.item_state(item_id) == "pending_approval"
    with sessions() as session:
        rows = session.scalars(select(Approval.item_id)).all()
    assert rows == [item_id]
    assert run_state(sessions, desk.run_id) == "awaiting_approval"


def test_the_pass_leaves_a_running_run_to_its_worker(sessions: sessionmaker[Session]) -> None:
    """A guard for C23 and C24 together (each alone is covered by the other): a
    `draft_saved` item of a run a worker holds (`running`) is the loop's to queue, never the
    pass's."""
    desk = Desk(sessions)
    item_id = _unqueued(desk, "3")
    set_state(sessions, run=desk.run_id, state="running")
    commit_approved(sessions)
    assert desk.item_state(item_id) == "draft_saved"
    assert run_state(sessions, desk.run_id) == "running"


def test_one_refused_commit_does_not_stop_the_pass(sessions: sessionmaker[Session]) -> None:
    """C20: a decision whose body changed is refused and logged; the next one still
    commits."""
    desk = Desk(sessions)
    first, first_item = desk.pending("Konzept 3", concept_key="3")
    second, second_item = desk.pending("Konzept 12", concept_key="12")
    decide(desk, first)
    decide(desk, second)
    with sessions.begin() as session:
        session.execute(
            update(Draft).where(Draft.id == first).values(body=desk.body("changed afterwards"))
        )
    commit_approved(sessions)
    assert desk.item_state(first_item) == "approved"
    assert desk.item_state(second_item) == "committed"
    assert [r.decision_id for r in records(sessions)] == [decision_id(sessions, second)]


def test_an_orphan_waits_while_the_key_is_undecided(sessions: sessionmaker[Session]) -> None:
    """C28: the item that lost the draft is only superseded once the key is decided; while
    the newer item is still pending it stays `draft_saved`."""
    desk = Desk(sessions)
    _, orphan = desk.pending("Konzept 3", concept_key="3")
    desk.take_over("3", "Konzept 3 (second read)")
    set_state(sessions, item=orphan, state="draft_saved")
    commit_approved(sessions)
    assert desk.item_state(orphan) == "draft_saved"
    assert run_state(sessions, desk.run_id) == "awaiting_approval"


def test_a_replay_settles_the_run_of_a_superseded_item(sessions: sessionmaker[Session]) -> None:
    """D2: a replayed decision settles the runs of the items it superseded too, so a crash
    before their settle heals on the retry."""
    desk = Desk(sessions)
    draft_id, older = desk.pending("Konzept 3", concept_key="3")
    newer = desk.take_over("3", "Konzept 3 (second read)")
    api = http.client(desk.store)
    key = new_key()
    first = http.decide(api, draft_id, key, action="reject", reason="Z2 is misread")
    assert first.status_code == 200, first.text
    assert desk.item_state(older) == "rejected" and desk.item_state(newer) == "rejected"
    assert run_state(sessions, desk.run_id) == "done"
    set_state(sessions, run=desk.run_id, state="awaiting_approval")
    again = http.decide(api, draft_id, key, action="reject", reason="Z2 is misread")
    assert again.status_code == 200, again.text
    assert run_state(sessions, desk.run_id) == "done"


def test_an_empty_if_match_is_refused(sessions: sessionmaker[Session]) -> None:
    """V2: `If-Match: ""` names no body hash; it is refused like a missing header."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = http.client(desk.store)
    for empty in ('""', 'W/""'):
        response = http.decide(api, draft_id, if_match=empty, action="approve")
        assert response.status_code == 428, response.text
    assert desk.item_state(item_id) == "pending_approval"


def test_the_registry_refuses_a_decision_id_that_is_no_row_id(
    sessions: sessionmaker[Session],
) -> None:
    """G2: the registry's `commit_record` refuses a non-numeric id as `invalid_args`."""
    from mkc.harness.registry import default_registry
    from mkc.harness.tools import ToolEnv
    from mkc.models.types import ToolCall

    registry = default_registry(sessions=sessions)
    call = ToolCall(id="c", name="commit_record", args={"decision_id": "1; drop"})
    result = registry.execute(call, "run", ToolEnv(1, 1, "h", "3"))
    assert result.error is not None and result.error.code == "invalid_args"


def test_the_registry_commits_a_decision(sessions: sessionmaker[Session]) -> None:
    """G1: with `sessions` the registry's `commit_record` is the real one."""
    from mkc.harness.registry import default_registry
    from mkc.harness.tools import ToolEnv
    from mkc.models.types import ToolCall

    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)
    stored = str(decision_id(sessions, draft_id))
    registry = default_registry(sessions=sessions)
    call = ToolCall(id="c", name="commit_record", args={"decision_id": stored})
    result = registry.execute(call, "run", ToolEnv(desk.run_id, item_id, desk.digest, "3"))
    assert result.ok, result
    [record] = records(sessions)
    assert result.data == {"record_id": record.id}
    with sessions() as session:
        assert session.get_one(Run, desk.run_id).state == "done"
        assert session.get_one(Item, item_id).state == "committed"
