"""Guards (green on purpose): the MKC-29 fixtures say what the red tests assume.

The edited bodies that the API must refuse are no `MesskonzeptDraft`, the good ones are; on
the desk's document `validate_draft` finds no error in the correct draft and `lbs_not_printed`
in the one with an unprinted `stated` code.
"""

from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.operations import DocumentOps
from mkc.harness.registry import default_registry
from mkc.harness.tools import ToolCall, ToolEnv
from tests.extraction.validation import LBS_NOT_PRINTED, OTHER_VALID, codes_of, errors, lbs
from tests.review.desk import Desk


def _validate(desk: Desk, item_id: int, body: dict[str, Any]) -> list[str]:
    documents = DocumentOps(desk.sessions, desk.store)
    registry = default_registry(sessions=desk.sessions, documents=documents)
    env = ToolEnv(desk.run_id, item_id, desk.digest, "Konzept 3", step=1)
    call = ToolCall(id="v", name="validate_draft", args={"draft": body})
    return codes_of(errors(registry.execute(call, "item", env)))


def test_the_bad_edits_are_no_draft_and_the_good_ones_are(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    for bad in (
        desk.body("x", meters=[]),
        desk.body("x", status="approved"),
        desk.body("x", source={"document": desk.digest, "page": 0}),
    ):
        with pytest.raises(ValidationError):
            MesskonzeptDraft.model_validate(bad)
    MesskonzeptDraft.model_validate(desk.body("Konzept 3 (corrected title)"))
    MesskonzeptDraft.model_validate(desk.body("x", lbs=[lbs(OTHER_VALID)]))


def test_validate_draft_on_the_desk(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    _, item_id = desk.pending("Konzept 3")
    assert _validate(desk, item_id, desk.body("Konzept 3")) == []
    assert LBS_NOT_PRINTED in _validate(desk, item_id, desk.body("x", lbs=[lbs(OTHER_VALID)]))


def test_a_later_save_takes_over_the_draft_and_its_queue_row(
    sessions: sessionmaker[Session],
) -> None:
    """The take-over the settle tests build on, also after a reject (no lock, decision 83)."""
    from sqlalchemy import select, update

    from mkc.db.models import Approval, Item

    desk = Desk(sessions)
    draft_id, older = desk.pending("Konzept 3", concept_key="3")
    with sessions.begin() as session:
        session.execute(update(Item).where(Item.id == older).values(state="rejected"))
    newer = desk.take_over("3", "Konzept 3 (second read)")
    assert desk.key_states("3") == ["rejected", "pending_approval"]
    assert desk.draft_body(draft_id)["title"] == "Konzept 3 (second read)"
    with sessions() as session:
        owners = session.scalars(select(Approval.item_id).where(Approval.draft_id == draft_id))
        assert list(owners) == [newer]


def test_the_blind_labels_are_drafts_and_only_the_image_breaks_the_facts_rule() -> None:
    from mkc.gold.facts import facts_only_problems
    from tests.review.test_review_blind import _label

    good = _label()
    image = _label("data:image/png;base64,iVBORw0KGgoAAAANSUhEUg")
    MesskonzeptDraft.model_validate(good)
    MesskonzeptDraft.model_validate(image)
    assert facts_only_problems(good) == []
    assert facts_only_problems(image)
    with pytest.raises(ValidationError):
        MesskonzeptDraft.model_validate(good | {"meters": []})
