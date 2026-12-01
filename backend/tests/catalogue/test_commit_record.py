"""MKC-30 (feature 41, decision 56, Review Focus 3): an approval becomes one catalogue record.

- `messkonzept` (migration `0017`, additive) is unique on the record key (document hash,
  concept key); a second commit of the same key leaves exactly one record.
- The worker commits an `approved` item's body from its stored decision (decision 99): the
  draft row's body, whose hash is the decision's `body_hash` (an edit's body after an edit).
- A crash between the decision and the commit, or inside the commit, loses nothing and
  repeats nothing: the next pass commits from the stored decision.
- The run reaches `done` only when every item is `committed`, `rejected` or `failed`.

Pinned names: `tests/catalogue/bench.py`.
"""

import threading
import time
from datetime import UTC, datetime
from typing import Any

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from mkc.config import Settings
from mkc.db.models import Draft
from mkc.harness.drafts import body_hash
from tests.catalogue.bench import (
    decide,
    decision_id,
    decision_row,
    records,
    run_state,
    set_state,
)
from tests.catalogue.conftest import ALEMBIC_INI
from tests.extraction.diagrams import PV_PAGE, add_item
from tests.review import desk as http
from tests.review.desk import ADMIN_ID, Desk

COLUMNS = {
    "id", "document_hash", "concept_key", "body", "body_hash", "item_id", "decision_id",
    "approved_by", "approved_at", "committed_at",
}  # fmt: skip
"""The columns lane B's MKC-37 may read (more are allowed)."""


def commit_record(sessions: sessionmaker[Session], decision: int) -> int:
    from mkc.harness.commit import commit_record as commit

    return commit(sessions, decision)


def commit_approved(sessions: sessionmaker[Session]) -> Any:
    from mkc.harness.commit import commit_approved as commit

    return commit(sessions)


# --- the table ------------------------------------------------------------------------------


def test_migration_0017_follows_0016() -> None:
    script = ScriptDirectory.from_config(Config(str(ALEMBIC_INI)))
    revision = script.get_revision("0017")
    assert revision is not None
    assert revision.down_revision == "0016"


def test_the_messkonzept_table_has_the_pinned_columns(engine: Engine) -> None:
    found = inspect(engine)
    assert found.has_table("messkonzept")
    columns = {c["name"]: c for c in found.get_columns("messkonzept")}
    assert set(columns) >= COLUMNS, sorted(COLUMNS - set(columns))
    for name in ("document_hash", "concept_key", "body", "body_hash", "approved_by",
                 "approved_at"):  # fmt: skip
        assert columns[name]["nullable"] is False, name
    for name in ("item_id", "decision_id"):  # an imported record has neither (a restore)
        assert columns[name]["nullable"] is True, name
    unique = [set(u["column_names"]) for u in found.get_unique_constraints("messkonzept")]
    unique += [set(i["column_names"]) for i in found.get_indexes("messkonzept") if i.get("unique")]
    assert {"document_hash", "concept_key"} in unique
    assert columns["committed_at"]["default"] is not None, "a server default (now())"


def _schema(engine: Engine) -> dict[str, list[tuple[str, str, bool]]]:
    """Every table with its columns (name, type, nullable), alembic's own table left out."""
    found = inspect(engine)
    return {
        table: [(c["name"], str(c["type"]), bool(c["nullable"])) for c in found.get_columns(table)]
        for table in found.get_table_names()
        if table != "alembic_version"
    }


def test_migration_0017_is_additive(engine: Engine) -> None:
    """Decision 48: `0017` adds `messkonzept` and changes no table or column of `0016`; its
    downgrade removes only that table. The database is left at head."""
    from alembic import command

    config = Config(str(ALEMBIC_INI))
    try:
        command.downgrade(config, "0016")
        before = _schema(engine)
        command.upgrade(config, "0017")  # MKC-30.12: head is 0018 now
        after = _schema(engine)
        assert "messkonzept" in after and "messkonzept" not in before
        assert {t: c for t, c in after.items() if t != "messkonzept"} == before
        command.downgrade(config, "0016")
        assert _schema(engine) == before
    finally:
        command.upgrade(config, "head")


def test_commit_record_is_never_a_model_tool(sessions: sessionmaker[Session]) -> None:
    """Decision 53, coordinator ruling: `commit_record` is a run-level operation with a side
    effect; no item context (the model's allow-list) offers it, also with a database. A
    guard: green before MKC-30 too."""
    from mkc.harness.registry import default_registry
    from mkc.harness.tools import ToolEnv
    from mkc.models.types import ToolCall

    registry = default_registry(sessions=sessions)
    assert "commit_record" not in {t.name for t in registry.for_context("item")}
    [tool] = [t for t in registry.for_context("run") if t.name == "commit_record"]
    assert tool.side_effect is True
    call = ToolCall(id="c", name="commit_record", args={"draft_id": "1"})
    result = registry.execute(call, "item", ToolEnv(1, 1, "h", "3"))
    assert result.error is not None and result.error.code == "tool_not_allowed"


def test_a_second_record_of_one_key_is_refused(sessions: sessionmaker[Session]) -> None:
    """Decision 56: the unique constraint on the record key."""
    from mkc.db.models import Messkonzept

    body = Desk(sessions).body("Konzept 3")

    def row() -> Any:
        return Messkonzept(
            document_hash="sha256:doc", concept_key="3", body=body, body_hash=body_hash(body),
            approved_by=ADMIN_ID, approved_at=datetime.now(UTC),
        )  # fmt: skip

    with sessions.begin() as session:
        session.add(row())
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.add(row())
    assert len(records(sessions)) == 1


# --- commit_record ----------------------------------------------------------------------------


def test_commit_record_commits_the_approved_body(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    edited = desk.body("Konzept 3 (edited by the reviewer)")
    decide(desk, draft_id, "edit", edited=edited)
    stored = decision_row(sessions, draft_id)

    record_id = commit_record(sessions, stored.id)

    [record] = records(sessions)
    assert record.id == record_id
    assert (record.document_hash, record.concept_key) == (desk.digest, "3")
    assert record.body == edited
    assert record.body_hash == body_hash(edited) == stored.body_hash
    assert record.approved_by == ADMIN_ID
    assert record.approved_at == stored.created_at
    assert (record.item_id, record.decision_id) == (item_id, stored.id)
    assert desk.item_state(item_id) == "committed"
    assert run_state(sessions, desk.run_id) == "done"


def test_commit_record_twice_leaves_one_record(sessions: sessionmaker[Session]) -> None:
    """Decision 56's note: a double commit leaves one record (the same id twice)."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)
    stored = decision_id(sessions, draft_id)
    first = commit_record(sessions, stored)
    second = commit_record(sessions, stored)
    assert first == second
    assert [r.id for r in records(sessions)] == [first]
    assert desk.item_state(item_id) == "committed"


def test_a_body_that_differs_from_the_decision_is_not_committed(
    sessions: sessionmaker[Session],
) -> None:
    """The decision keeps only the hash of the body it approved (decision 99 (2)). If the
    draft row no longer has that body (it can't by decision 85, but the commit must not trust
    that), the commit is refused: no record, the item stays `approved`."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)
    with sessions.begin() as session:
        row = session.get_one(Draft, draft_id)
        row.body = desk.body("Konzept 3 (changed after the approval)")
    with pytest.raises(ValueError):
        commit_record(sessions, decision_id(sessions, draft_id))
    assert records(sessions) == []
    assert desk.item_state(item_id) == "approved"


def test_a_reject_is_never_committed(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id, "reject")
    with pytest.raises(ValueError):
        commit_record(sessions, decision_id(sessions, draft_id))
    commit_approved(sessions)
    assert records(sessions) == []
    assert desk.item_state(item_id) == "rejected"


def test_two_workers_commit_one_decision_once(sessions: sessionmaker[Session]) -> None:
    """Two sessions at once on one decision: one record, both get its id."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)
    stored = decision_id(sessions, draft_id)
    start = threading.Barrier(2)
    answers: list[Any] = []

    def commit() -> None:
        start.wait(timeout=10)
        try:
            answers.append(commit_record(sessions, stored))
        except Exception as error:  # the test reports it below
            answers.append(error)

    threads = [threading.Thread(target=commit, daemon=True) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert len(answers) == 2, answers
    assert not [a for a in answers if isinstance(a, Exception)], answers
    [record] = records(sessions)
    assert answers == [record.id, record.id]
    assert desk.item_state(item_id) == "committed"


def test_double_approval_commits_once(sessions: sessionmaker[Session]) -> None:
    """Review Focus 3: two tabs approve the same draft at the same moment (two requests,
    two idempotency keys, two sessions). One decision is taken, the other refused, and the
    worker's passes (run twice) leave exactly one record."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    api = http.client(desk.store)
    answers: list[Any] = []

    def approve() -> None:
        answers.append(http.decide(api, draft_id, action="approve"))

    hold = sessions()
    tabs = [threading.Thread(target=approve, daemon=True) for _ in range(2)]
    try:
        hold.execute(select(Draft.id).where(Draft.id == draft_id).with_for_update())
        for tab in tabs:
            tab.start()
        time.sleep(0.5)  # both requests wait on the draft row
        assert answers == [], "a decision finished while the draft row was held"
    finally:
        hold.rollback()
        hold.close()
    for tab in tabs:
        tab.join(timeout=30)
    assert sorted(a.status_code for a in answers) == [200, 409], [a.text for a in answers]

    commit_approved(sessions)
    commit_approved(sessions)

    [record] = records(sessions)
    assert (record.document_hash, record.concept_key) == (desk.digest, "3")
    assert desk.item_state(item_id) == "committed"
    assert run_state(sessions, desk.run_id) == "done"


# --- after a crash ------------------------------------------------------------------------


def test_commit_after_crash_resumes_from_stored_decision(
    sessions: sessionmaker[Session],
) -> None:
    """The decision is stored, then the process dies before any commit. The next pass
    commits the body the reviewer decided (an edit's body), once."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    edited = desk.body("Konzept 3 (edited before the crash)")
    decide(desk, draft_id, "edit", edited=edited)
    assert desk.item_state(item_id) == "approved"
    assert records(sessions) == []  # the crash: nothing committed

    commit_approved(sessions)

    [record] = records(sessions)
    assert record.body == edited
    assert record.body_hash == decision_row(sessions, draft_id).body_hash
    assert record.decision_id == decision_id(sessions, draft_id)
    assert desk.item_state(item_id) == "committed"
    assert run_state(sessions, desk.run_id) == "done"


def test_a_record_stored_before_a_crash_is_not_stored_again(
    sessions: sessionmaker[Session],
) -> None:
    """The record is in, but the item still reads `approved` and the run is not settled (a
    crash inside the commit): the next pass keeps the one record and finishes the rest."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)
    first = commit_record(sessions, decision_id(sessions, draft_id))
    set_state(sessions, item=item_id, state="approved")
    set_state(sessions, run=desk.run_id, state="awaiting_approval")

    commit_approved(sessions)

    assert [r.id for r in records(sessions)] == [first]
    assert desk.item_state(item_id) == "committed"
    assert run_state(sessions, desk.run_id) == "done"


def test_a_run_left_unsettled_after_its_commit_is_settled(
    sessions: sessionmaker[Session],
) -> None:
    """Every item is committed but the run still reads `awaiting_approval` (a crash between
    the commit and `settle_run`): the next pass settles it."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)
    commit_record(sessions, decision_id(sessions, draft_id))
    set_state(sessions, run=desk.run_id, state="awaiting_approval")

    commit_approved(sessions)

    assert run_state(sessions, desk.run_id) == "done"


# --- the worker -------------------------------------------------------------------------------


def test_the_worker_commits_an_approval(sessions: sessionmaker[Session]) -> None:
    """Feature 41: the worker commits on the approval event. `Executor.run_once` runs the
    commit pass, also when no run is claimable (the run awaits approval, so `claim_run`
    never takes it). No model call is made."""
    from mkc.worker.executor import Executor

    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    decide(desk, draft_id)

    def no_client() -> Any:
        raise AssertionError("a commit needs no model client")

    worker = Executor(
        Settings(worker_poll_seconds=0.05), sessions=sessions, client_factory=no_client,
        owner="w-commit",
    )  # fmt: skip
    worker.run_once()

    [record] = records(sessions)
    assert record.decision_id == decision_id(sessions, draft_id)
    assert desk.item_state(item_id) == "committed"
    assert run_state(sessions, desk.run_id) == "done"


# --- success criterion 1: `done` only when every item is settled ---------------------------


def test_the_run_is_done_only_when_every_item_is_committed_rejected_or_failed(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    first, first_item = desk.pending("Konzept 3", concept_key="3")
    second, second_item = desk.pending("Konzept 12", concept_key="12")
    with sessions.begin() as session:
        failed = add_item(session, desk.run_id, desk.digest, desk.operator_id, PV_PAGE,
                          state="failed", concept_key="3.3").id  # fmt: skip

    decide(desk, first)
    commit_approved(sessions)
    assert desk.item_state(first_item) == "committed"
    assert run_state(sessions, desk.run_id) == "awaiting_approval", "item 12 still pending"

    decide(desk, second)
    assert run_state(sessions, desk.run_id) == "awaiting_approval", "item 12 not committed"
    commit_approved(sessions)

    assert [desk.item_state(i) for i in (first_item, second_item, failed)] == [
        "committed", "committed", "failed",
    ]  # fmt: skip
    assert run_state(sessions, desk.run_id) == "done"


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_an_item_that_crashed_before_its_enqueue_does_not_hold_its_run(
    sessions: sessionmaker[Session], action: str
) -> None:
    """Decision 99 (7), carried review finding 3: an item saved the key's draft, a later
    item saved it again and queued it, and the first crashed before its enqueue: it is
    `draft_saved`, owns no draft row and has no queue row. Once the key is decided and the
    worker's pass has run, it is settled (assumed `rejected`, superseded like an older
    pending item, decision 99 (6); `failed` is accepted too) and its run is `done`."""
    desk = Desk(sessions)
    draft_id, orphan = desk.pending("Konzept 3", concept_key="3")
    newer = desk.take_over("3", "Konzept 3 (second read)")
    set_state(sessions, item=orphan, state="draft_saved")
    assert run_state(sessions, desk.run_id) == "awaiting_approval"

    decide(desk, draft_id, action)
    commit_approved(sessions)

    assert desk.item_state(newer) == ("committed" if action == "approve" else "rejected")
    assert desk.item_state(orphan) in {"rejected", "failed"}
    assert run_state(sessions, desk.run_id) == "done"
    assert len(records(sessions)) == (1 if action == "approve" else 0)
