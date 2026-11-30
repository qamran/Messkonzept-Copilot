"""MKC-29 (development agent): what the queue shows besides the draft.

- `save_draft` accepts drafts with errors (decision 93 (4)) and the validation report lives
  only in a turn's tool result, so the queue re-runs `validate_draft`'s code-only rules (no
  inference call) on each draft and lists its `errors` and `warnings` (PR #256 review).
- Each entry carries `body_hash`, the hash a decision sends back in `If-Match` (Q4).
- The decision layer degrades (decision 97 (3), Q5): with no client, or a client whose calls
  fail, the queue still loads in creation order and `unchecked` names the checks that did
  not run (`priority`, `injection`).
"""

from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from mkc.decision.types import DecisionError
from tests.extraction.validation import CONSUMPTION, LBS_NOT_PRINTED, OTHER_VALID, lbs
from tests.review.desk import QUEUE, Desk, admin, client, entries

CHECKS = {"priority", "injection"}


def _codes(findings: list[dict[str, Any]]) -> list[str]:
    return [f["code"] for f in findings]


def test_the_queue_shows_the_code_only_validation(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    good, _ = desk.pending("Konzept A")
    shifted, _ = desk.pending("Konzept B", body=desk.body("Konzept B", lbs=[lbs(OTHER_VALID)]))
    # Inferred only: the full tool would call the inference model; the queue must not.
    inferred, _ = desk.pending(
        "Konzept C", body=desk.body("Konzept C", lbs=[lbs(CONSUMPTION, provenance="inferred")])
    )
    queue = entries(client(desk.store).get(QUEUE, headers=admin()))
    listed = {int(e["draft_id"]): e for e in queue}
    assert listed[good]["errors"] == []
    assert LBS_NOT_PRINTED in _codes(listed[shifted]["errors"])
    assert isinstance(listed[inferred]["errors"], list)
    assert all(isinstance(e["warnings"], list) for e in listed.values())


def test_each_entry_has_a_body_hash(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    first, _ = desk.pending("Konzept A")
    second, _ = desk.pending("Konzept B")
    api = client(desk.store)
    once = {int(e["draft_id"]): e["body_hash"] for e in entries(api.get(QUEUE, headers=admin()))}
    again = {int(e["draft_id"]): e["body_hash"] for e in entries(api.get(QUEUE, headers=admin()))}
    assert once == again
    assert once[first] != once[second]
    assert all(len(h) == 64 for h in once.values())


def test_without_a_decision_client_the_queue_names_the_unchecked(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    ids = [desk.pending(f"Konzept {n}")[0] for n in "ABC"]
    queue = entries(client(desk.store, None).get(QUEUE, headers=admin()))
    assert [int(e["draft_id"]) for e in queue] == ids, "creation order"
    for entry in queue:
        assert entry["priority"] is None and entry["flagged"] is None
        assert set(entry["unchecked"]) == CHECKS


class Failing:
    def score(self, *args: Any) -> Any:
        raise DecisionError("the provider answered nonsense")

    def decide(self, *args: Any) -> Any:
        raise DecisionError("the provider answered nonsense")


def test_a_failing_decision_client_degrades(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    ids = [desk.pending(f"Konzept {n}")[0] for n in "AB"]
    queue = entries(client(desk.store, Failing()).get(QUEUE, headers=admin()))
    assert [int(e["draft_id"]) for e in queue] == ids
    for entry in queue:
        assert entry["priority"] is None and entry["flagged"] is None
        assert set(entry["unchecked"]) == CHECKS


def test_a_missing_document_leaves_the_validation_unchecked(
    sessions: sessionmaker[Session],
) -> None:
    from tests.extraction.conftest import MemoryStore

    desk = Desk(sessions)
    desk.pending("Konzept A")
    [entry] = entries(client(MemoryStore()).get(QUEUE, headers=admin()))
    assert "validation" in entry["unchecked"]
    assert entry["errors"] == [] and entry["warnings"] == []


def test_an_unreadable_region_leaves_its_checks_unchecked(
    sessions: sessionmaker[Session],
) -> None:
    """A task page past the document's end: the queue still loads, and the validation and
    the injection guard are named as not run (an unread text is never "clean")."""
    from sqlalchemy import update

    from mkc.db.models import Item
    from tests.review.test_review_priority import StubDecisions

    desk = Desk(sessions)
    _, item_id = desk.pending("Konzept A")
    with sessions.begin() as session:
        session.execute(
            update(Item).where(Item.id == item_id).values(task={"page": 99, "bbox": None})
        )
    [entry] = entries(client(desk.store, StubDecisions()).get(QUEUE, headers=admin()))
    assert {"validation", "injection"} <= set(entry["unchecked"])
    assert entry["flagged"] is None
