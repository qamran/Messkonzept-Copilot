"""MKC-617 (the user, 09.12.2026: build it in this release): the review queue computes each
draft's priority and injection check once and stores it (table `decision_check`, decision
293), so loading the queue again makes no model call. A stored check is keyed by its exact
input (the draft and the region's text) and what answers it (MKC-621: the decision backend,
the resolved `decide` model, prompt and bands, and the questions; see
`test_review_decision_key.py`): an edited draft or a new `decide` model is checked again.
A check that failed (a `ModelError`) is not stored, so the next load tries it again.
"""

from types import SimpleNamespace
from typing import Any

from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, ModelSetting
from mkc.models.types import TransientModelError
from tests.review.desk import QUEUE, Desk, admin, client, entries


class Counting:
    """A `DecisionClient` stand-in that counts its calls; `down` makes every call fail."""

    def __init__(self, *, down: bool = False) -> None:
        self.calls = 0
        self.down = down

    def _call(self) -> None:
        self.calls += 1
        if self.down:
            raise TransientModelError("provider down")

    def score(self, question: str, rubric: Any, state: str) -> Any:
        self._call()
        return SimpleNamespace(score=1.5, probabilities={}, confidence=0.9)

    def decide(self, state: str, questions: dict[str, Any]) -> Any:
        self._call()
        nouls = {qid: SimpleNamespace(probability=0.01) for qid in questions}
        return SimpleNamespace(nouls=nouls, choices={}, scores={}, model_id="stub")


def _load(desk: Desk, stub: Counting) -> list[dict[str, Any]]:
    return entries(client(desk.store, stub).get(QUEUE, headers=admin()))


def test_a_second_load_makes_no_model_call(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    desk.pending("Konzept A")
    desk.pending("Konzept B")
    stub = Counting()
    first = _load(desk, stub)
    made = stub.calls
    assert made > 0
    second = _load(desk, stub)
    assert stub.calls == made
    assert [e["priority"] for e in second] == [e["priority"] for e in first]
    assert all(e["priority"] == 1.5 and "priority" not in e["unchecked"] for e in second)


def test_an_edited_draft_is_checked_again(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept A")
    stub = Counting()
    _load(desk, stub)
    made = stub.calls
    with sessions.begin() as session:
        session.execute(
            update(Draft).where(Draft.id == draft_id).values(body=desk.body("Konzept A, edited"))
        )
    _load(desk, stub)
    assert stub.calls > made


def test_a_new_decide_model_checks_again(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    desk.pending("Konzept A")
    stub = Counting()
    _load(desk, stub)
    made = stub.calls
    with sessions.begin() as session:
        session.add(ModelSetting(kind="role", key="decide", reset=False, reason="test",
                                 created_by="user_admin_1",
                                 value={"provider": "openrouter", "model": "x/y"}))  # fmt: skip
    _load(desk, stub)
    assert stub.calls > made


def test_a_failed_check_is_not_stored(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    desk.pending("Konzept A")
    down = Counting(down=True)
    first = _load(desk, down)
    assert "priority" in first[0]["unchecked"]
    up = Counting()
    second = _load(desk, up)
    assert up.calls > 0
    assert second[0]["priority"] == 1.5
