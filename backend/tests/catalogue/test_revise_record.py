"""MKC-288: an admin revises a committed catalogue record; the earlier body is kept.

The lane brief's rulings: the record stays one row per record key (decision 56), updated in
place; the replaced row is first copied into `messkonzept_revision` with who revised it and
when; nothing is deleted. The reviser's submit is the human decision (no second approver).
"Once": a replay or a parallel second revision with the same `If-Match` changes nothing.
The refusals (access, preconditions, the body's checks) are in `test_revise_checks.py`.
Pinned names: `tests/catalogue/revise.py`.
"""

import threading
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from tests.catalogue.revise import (
    REVISER_ID,
    catalogue_rows,
    committed,
    hash_of,
    history,
    normal,
    record_path,
    revise,
    reviser,
    revision_path,
    row,
)
from tests.review.desk import ADMIN_ID, Desk, client

KEY_COLUMNS = ("id", "document_hash", "concept_key")
EARLIER = ("body", "body_hash", "approved_by", "approved_at", "item_id", "decision_id",
           "committed_at")  # fmt: skip


def _setup(sessions: sessionmaker[Session]) -> tuple[Desk, Any, int]:
    desk = Desk(sessions)
    return desk, client(desk.store), committed(desk)


# --- a revision ---------------------------------------------------------------------------


def test_a_revision_replaces_the_body_once_and_keeps_the_earlier_one(
    sessions: sessionmaker[Session],
) -> None:
    desk, api, record_id = _setup(sessions)
    old = row(sessions, record_id)
    new_body = normal(desk.body("Konzept 3 (revised)"))

    response = revise(api, record_id, new_body, sessions=sessions)

    assert response.status_code == 200, response.text
    [now] = catalogue_rows(sessions)  # still one row: updated in place under the same key
    assert {k: now[k] for k in KEY_COLUMNS} == {k: old[k] for k in KEY_COLUMNS}
    assert now["body"] == new_body
    assert now["body_hash"] == hash_of(new_body)
    assert now["approved_by"] == REVISER_ID  # the reviser's submit is the approval
    assert now["approved_at"] > old["approved_at"]
    [earlier] = history(sessions, record_id)
    assert {k: earlier[k] for k in EARLIER} == {k: old[k] for k in EARLIER}
    assert earlier["approved_by"] == ADMIN_ID
    assert earlier["revised_by"] == REVISER_ID
    assert earlier["revised_at"] is not None
    answer = response.json()
    assert answer["record_id"] == record_id
    assert answer["body"] == new_body and answer["body_hash"] == hash_of(new_body)
    assert [h["body_hash"] for h in answer["history"]] == [old["body_hash"]]


def test_a_second_revision_keeps_both_earlier_bodies(sessions: sessionmaker[Session]) -> None:
    desk, api, record_id = _setup(sessions)
    first = row(sessions, record_id)["body"]
    second = normal(desk.body("Konzept 3 (second)"))
    third = normal(desk.body("Konzept 3 (third)"))
    assert revise(api, record_id, second, sessions=sessions).status_code == 200
    assert revise(api, record_id, third, sessions=sessions).status_code == 200

    assert [h["body"] for h in history(sessions, record_id)] == [first, second]
    assert len(catalogue_rows(sessions)) == 1
    shown = api.get(record_path(record_id), headers=reviser()).json()
    assert shown["body"] == third
    assert [h["body"] for h in shown["history"]] == [second, first]  # newest first


def test_a_replay_with_the_old_hash_changes_nothing(sessions: sessionmaker[Session]) -> None:
    """ "Once": the same request sent again (a double click) names a hash that is gone."""
    desk, api, record_id = _setup(sessions)
    seen = f'"{row(sessions, record_id)["body_hash"]}"'
    body = normal(desk.body("Konzept 3 (revised)"))
    assert revise(api, record_id, body, if_match=seen).status_code == 200
    after = catalogue_rows(sessions)

    again = revise(api, record_id, body, if_match=seen)

    assert again.status_code == 412, again.text
    assert catalogue_rows(sessions) == after
    assert len(history(sessions, record_id)) == 1


def test_two_parallel_revisions_with_one_hash_change_the_record_once(
    sessions: sessionmaker[Session],
) -> None:
    desk, api, record_id = _setup(sessions)
    seen = f'"{row(sessions, record_id)["body_hash"]}"'
    bodies = [normal(desk.body("Konzept 3 (tab A)")), normal(desk.body("Konzept 3 (tab B)"))]
    start = threading.Barrier(2)
    codes: list[int] = []

    def send(body: dict[str, Any]) -> None:
        start.wait()
        codes.append(revise(api, record_id, body, if_match=seen).status_code)

    threads = [threading.Thread(target=send, args=(b,)) for b in bodies]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(codes) == [200, 412], codes
    assert len(history(sessions, record_id)) == 1
    assert row(sessions, record_id)["body"] in bodies


# --- the detail and the public catalogue ------------------------------------------------------


def test_the_detail_shows_the_record_and_its_history(sessions: sessionmaker[Session]) -> None:
    desk, api, record_id = _setup(sessions)
    old = row(sessions, record_id)

    fresh = api.get(record_path(record_id), headers=reviser())
    assert fresh.status_code == 200, fresh.text
    shown = fresh.json()
    assert shown["record_id"] == record_id
    assert shown["document_hash"] == old["document_hash"]
    assert shown["concept_key"] == old["concept_key"]
    assert shown["body"] == old["body"] and shown["body_hash"] == old["body_hash"]
    assert shown["approved_by"] == ADMIN_ID and shown["approved_at"]
    assert shown["history"] == []

    revised = normal(desk.body("Konzept 3 (revised)"))
    assert revise(api, record_id, revised, sessions=sessions).status_code == 200
    [earlier] = api.get(record_path(record_id), headers=reviser()).json()["history"]
    assert earlier["body"] == old["body"] and earlier["body_hash"] == old["body_hash"]
    assert earlier["approved_by"] == ADMIN_ID and earlier["approved_at"]
    assert earlier["revised_by"] == REVISER_ID and earlier["revised_at"]


def test_the_public_catalogue_shows_the_revision_and_no_approver(
    sessions: sessionmaker[Session],
) -> None:
    """`GET /api/catalogue` (any signed-in user) lists the revised body and still never
    sends an approver's or reviser's id."""
    desk, api, record_id = _setup(sessions)
    revised = normal(desk.body("Konzept 3 (revised)"))
    assert revise(api, record_id, revised, sessions=sessions).status_code == 200
    listed = api.get("/api/catalogue", headers=reviser("member", sub="user_member_3"))
    assert listed.status_code == 200, listed.text
    assert "Konzept 3 (revised)" in listed.text
    assert ADMIN_ID not in listed.text and REVISER_ID not in listed.text


def test_the_revision_route_is_post_only(sessions: sessionmaker[Session]) -> None:
    _desk, api, record_id = _setup(sessions)
    for method in ("GET", "PUT", "DELETE"):
        assert api.request(method, revision_path(record_id), headers=reviser()).status_code == 405
