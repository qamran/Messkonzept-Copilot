"""MKC-29: the review queue API, admin only, decisions with an idempotency key.

Ticket tests: `test_non_admin_forbidden`, `test_edit_validates_against_schema`. Edges
(decision 54, design 8.2): approve `pending_approval -> approved` (then `committed` by the
harness's `commit_record`, MKC-30), reject `pending_approval -> rejected` with a reason, edit =
the edited body checked against `MesskonzeptDraft` and `validate_draft`'s errors (MKC-28)
before it is approved. Every negative check has a positive anchor in the same test, so a
missing route (404) never passes.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from tests.extraction.validation import LBS_NOT_PRINTED, OTHER_VALID, lbs
from tests.review.desk import (
    DECIDED,
    ISSUER,
    ORIGIN,
    QUEUE,
    Desk,
    admin,
    client,
    decide,
    decision_path,
    entries,
    new_key,
    queued_ids,
    region_path,
    token,
)

# --- admin only -------------------------------------------------------------------------------


def _routes(draft_id: int) -> list[tuple[str, str, dict[str, Any] | None]]:
    return [
        ("GET", QUEUE, None),
        ("GET", region_path(draft_id), None),
        ("POST", decision_path(draft_id), {"action": "approve"}),
        ("GET", "/api/review/blind", None),
        ("POST", "/api/review/blind/stromnetz-berlin:3.2", {"label": None}),
    ]


@pytest.mark.parametrize("role", [None, "member"])
def test_non_admin_forbidden(sessions: sessionmaker[Session], role: str | None) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    for method, path, body in _routes(draft_id):
        headers = {"Authorization": f"Bearer {token(role)}", "Idempotency-Key": new_key()}
        response = api.request(method, path, headers=headers, json=body)
        assert response.status_code == 403, (method, path, response.status_code)
        anonymous = api.request(method, path, headers={"Idempotency-Key": new_key()}, json=body)
        assert anonymous.status_code == 401, (method, path, anonymous.status_code)
    assert desk.item_state(item_id) == "pending_approval"
    # The anchor: the same request as an admin is served.
    assert entries(api.get(QUEUE, headers=admin()))


# --- the queue --------------------------------------------------------------------------------


def test_queue_lists_pending_drafts_with_their_body(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    first, _ = desk.pending("Konzept A")
    second, _ = desk.pending("Konzept B")
    queue = entries(client(desk.store).get(QUEUE, headers=admin()))
    listed = {int(e["draft_id"]): e for e in queue}
    assert set(listed) == {first, second}
    assert listed[first]["body"]["title"] == "Konzept A"
    assert listed[second]["body"]["lbs"][0]["provenance"] == "stated"


def test_queue_leaves_out_items_that_are_not_pending(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    waiting, _ = desk.pending("Konzept A")
    done, _ = desk.pending("Konzept B")
    api = client(desk.store)
    assert decide(api, done, action="approve").status_code == 200
    assert queued_ids(api) == [waiting]


# --- the idempotency key ------------------------------------------------------------------------


def test_a_decision_without_an_idempotency_key_is_refused(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    response = api.post(decision_path(draft_id), headers=admin(), json={"action": "approve"})
    assert response.status_code in {400, 422, 428}, response.text
    assert desk.item_state(item_id) == "pending_approval"
    # The anchor: with a key the same request is served.
    assert decide(api, draft_id, action="approve").status_code == 200
    assert desk.item_state(item_id) in DECIDED


def test_a_replay_with_the_same_key_gives_the_same_answer(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    key = new_key()
    first = decide(api, draft_id, key, action="reject", reason="Z2 is misread")
    assert first.status_code == 200, first.text
    assert first.json()["state"] == "rejected"
    again = decide(api, draft_id, key, action="reject", reason="Z2 is misread")
    assert (again.status_code, again.json()) == (first.status_code, first.json())
    assert desk.item_state(item_id) == "rejected"


def test_a_new_key_on_a_decided_draft_is_a_conflict(sessions: sessionmaker[Session]) -> None:
    """A second decision (another tab, a double click with a new key) changes nothing."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    assert decide(api, draft_id, action="approve").status_code == 200
    state = desk.item_state(item_id)
    assert state in DECIDED
    second = decide(api, draft_id, action="reject", reason="changed my mind")
    assert second.status_code == 409, second.text
    assert desk.item_state(item_id) == state


def test_the_same_key_with_another_body_is_refused(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    key = new_key()
    assert decide(api, draft_id, key, action="approve").status_code == 200
    reused = decide(api, draft_id, key, action="reject", reason="another body")
    assert reused.status_code in {409, 422}, reused.text
    assert desk.item_state(item_id) in DECIDED


def test_an_unknown_draft_is_not_found(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    api = client(desk.store)
    assert decide(api, draft_id + 1000, action="approve").status_code == 404
    assert decide(api, draft_id, action="approve").status_code == 200


# --- approve and reject -------------------------------------------------------------------------


def test_approve_moves_the_item_on(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    response = decide(client(desk.store), draft_id, action="approve")
    assert response.status_code == 200, response.text
    assert response.json()["state"] in DECIDED
    assert desk.item_state(item_id) in DECIDED


def test_reject_requires_a_reason(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    for body in ({"action": "reject"}, {"action": "reject", "reason": "   "}):
        assert decide(api, draft_id, **body).status_code == 422, body
        assert desk.item_state(item_id) == "pending_approval"
    response = decide(api, draft_id, action="reject", reason="Z2 is the wrong meter")
    assert response.status_code == 200, response.text
    assert response.json()["state"] == "rejected"
    assert desk.item_state(item_id) == "rejected"


def test_an_unknown_action_is_refused(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    assert decide(api, draft_id, action="commit").status_code == 422
    assert desk.item_state(item_id) == "pending_approval"
    assert decide(api, draft_id, action="approve").status_code == 200


# --- edit -----------------------------------------------------------------------------------------


def test_edit_validates_against_schema(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    original = desk.draft_body(draft_id)
    api = client(desk.store)
    bad_bodies = [
        desk.body("Konzept 3", meters=[]),  # a concept needs a meter
        desk.body("Konzept 3", status="approved"),  # an approval field (extra="forbid")
        desk.body("Konzept 3", source={"document": desk.digest, "page": 0}),
    ]
    for edited in bad_bodies:
        response = decide(api, draft_id, action="edit", edited=edited)
        assert response.status_code == 422, (edited, response.text)
        assert desk.item_state(item_id) == "pending_approval"
        assert desk.draft_body(draft_id) == original
    assert decide(api, draft_id, action="edit").status_code == 422, "edit needs `edited`"
    # The anchor: a valid edit is approved.
    good = desk.body("Konzept 3 (corrected title)")
    response = decide(api, draft_id, action="edit", edited=good)
    assert response.status_code == 200, response.text
    assert desk.item_state(item_id) in DECIDED


def test_an_edit_with_validation_errors_is_refused(sessions: sessionmaker[Session]) -> None:
    """`validate_draft` (MKC-28) runs on the edited body: a valid Codeliste code that the
    region does not print, marked `stated`, is `lbs_not_printed`, and the edit is refused
    with that code named (assumption 6)."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    wrong = desk.body("Konzept 3", lbs=[lbs(OTHER_VALID)])
    response = decide(api, draft_id, action="edit", edited=wrong)
    assert response.status_code == 422, response.text
    assert LBS_NOT_PRINTED in response.text
    assert desk.item_state(item_id) == "pending_approval"
    right = desk.body("Konzept 3", lbs=[lbs()])
    assert decide(api, draft_id, action="edit", edited=right).status_code == 200


def test_an_approved_edit_is_the_body_the_queue_keeps(sessions: sessionmaker[Session]) -> None:
    """The edited body, not the model's, is what an approval stands for: the few-shot
    examples (`select_examples`, PR #244 finding 7) read it for another operator."""
    from mkc.extraction.diagram import select_examples

    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3 (model)")
    edited = desk.body("Konzept 3 (reviewer)")
    assert decide(client(desk.store), draft_id, action="edit", edited=edited).status_code == 200
    with sessions() as session:
        titles = [e["title"] for e in select_examples(session, "sachsennetze")]
    assert titles == ["Konzept 3 (reviewer)"]


# --- the browser ----------------------------------------------------------------------------------


def test_the_browser_may_send_the_idempotency_key() -> None:
    """The frontend runs on another origin: the CORS preflight must allow the header (the
    middleware answers it, so no route or database is needed)."""
    from fastapi.testclient import TestClient

    from mkc.api.app import create_app
    from mkc.config import Settings

    settings = Settings(
        clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN], cors_origins=[ORIGIN]
    )
    response = TestClient(create_app(settings, key_resolver=lambda _t: None)).options(
        decision_path(1),
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,idempotency-key",
        },
    )
    assert response.status_code == 200, response.text
    allowed = response.headers.get("access-control-allow-headers", "").lower()
    assert "idempotency-key" in allowed, allowed
