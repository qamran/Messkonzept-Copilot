"""MKC-393 item 5 (coordinator ruling 6; PR #386 round 1 note N1): a record whose stored body
is invalid can be revised in "Catalogue records", from a form filled with that body.

Pinned (the smallest API change; red tests of the test agent):

- `GET /api/catalogue/{record_id}` (admin only) still answers 409 for an invalid stored body,
  and its `detail` gains `body`: the stored body exactly as stored (any JSON: an object, a
  list, a string), beside `message`, `record_id` and `body_hash` (unchanged).
- The list routes (`GET /api/catalogue`, `/comparison`; any reader) do not carry the stored
  body: each `invalid` entry keeps exactly `record_id`, `concept_key` and `document`.
- 401 and 403 on the detail route are unchanged (it stays admin only), so a non-admin never
  sees the stored body.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from tests.catalogue import shelf
from tests.catalogue.revise import record_path
from tests.catalogue.shelf import B44, BERLIN, CATALOGUE, COMPARISON, HASH, seed
from tests.review.desk import admin, client, token

STORED_HASH = "e" * 64

SHAPES: list[Any] = [
    {"operator": BERLIN, "number": "7.7", "title": "Synthetic broken record"},
    {"number": ["3"], "title": "x"},
    ["a", "list"],
    "a string",
]


def _seed(sessions: sessionmaker[Session], stored: Any) -> int:
    with sessions.begin() as session:
        row = Messkonzept(
            document_hash=HASH[BERLIN], concept_key="7.7", body=stored, body_hash=STORED_HASH,
            approved_by="user_synthetic_approver", approved_at=shelf.AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        return row.id


@pytest.mark.parametrize("stored", SHAPES, ids=["sparse", "list-in-field", "list", "string"])
def test_the_409_carries_the_stored_body(sessions: sessionmaker[Session], stored: Any) -> None:
    seed(sessions, [B44])
    bad = _seed(sessions, stored)

    response = client().get(record_path(bad), headers=admin())

    assert response.status_code == 409, response.text
    detail = response.json()["detail"]
    assert detail["record_id"] == bad
    assert detail["body_hash"] == STORED_HASH
    assert "invalid" in detail["message"]
    assert "body" in detail, "the 409 names the stored body, so the page can fill the form"
    assert detail["body"] == stored


@pytest.mark.parametrize("path", [CATALOGUE, COMPARISON])
def test_the_list_routes_never_carry_the_stored_body(
    sessions: sessionmaker[Session], path: str
) -> None:
    seed(sessions, [B44])
    _seed(sessions, SHAPES[0])
    from tests.advisor.test_rules_api import user

    response = shelf.client().get(path, headers=user())

    assert response.status_code == 200, response.text
    [entry] = response.json()["invalid"]
    assert set(entry) == {"record_id", "concept_key", "document"}
    assert SHAPES[0]["title"] not in response.text


@pytest.mark.parametrize(("role", "status"), [(None, 403), ("member", 403)])
def test_the_detail_stays_admin_only(
    sessions: sessionmaker[Session], role: str | None, status: int
) -> None:
    bad = _seed(sessions, SHAPES[0])
    api = client()

    assert api.get(record_path(bad)).status_code == 401
    response = api.get(record_path(bad), headers={"Authorization": f"Bearer {token(role)}"})
    assert response.status_code == status
    assert SHAPES[0]["title"] not in response.text
