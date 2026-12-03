"""MKC-288, the carried note of the PR #330 review: one invalid stored body made the
catalogue routes answer 500.

- `GET /api/catalogue` and `GET /api/catalogue/comparison` skip a record whose stored body
  is not a valid `MesskonzeptDraft` and flag it in a top-level list `invalid`
  (`[{"record_id", "concept_key", ...}]`; the operator can't be read from a bad body); the
  valid records are listed as before. With no invalid record `invalid` is `[]`.
- `GET /api/catalogue/{record_id}` (admin) answers a clear 4xx (409 or 422) naming the
  record, never 500.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from tests.catalogue import shelf
from tests.catalogue.revise import record_path
from tests.catalogue.shelf import B1, B44, BERLIN, CATALOGUE, COMPARISON, HASH, seed
from tests.review.desk import admin, client

BAD_BODY = {"operator": BERLIN, "number": "7.7", "title": "Synthetic broken record"}
"""No meters, no source: not a `MesskonzeptDraft`."""


def _seed_invalid(sessions: sessionmaker[Session]) -> int:
    with sessions.begin() as session:
        row = Messkonzept(
            document_hash=HASH[BERLIN], concept_key="7.7", body=BAD_BODY, body_hash="e" * 64,
            approved_by="user_synthetic_approver", approved_at=shelf.AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        return row.id


def _record_ids(value: Any) -> set[int]:
    """Every `record_id` anywhere in `value`."""
    if isinstance(value, dict):
        found = {value["record_id"]} if "record_id" in value else set()
        return found.union(*(_record_ids(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(_record_ids(v) for v in value))
    return set()


def _get(path: str) -> Any:
    response = shelf.client().get(path, headers=_user())
    assert response.status_code == 200, response.text
    return response.json()


def _user() -> dict[str, str]:
    from tests.advisor.test_rules_api import user

    return user()


@pytest.mark.parametrize("path", [CATALOGUE, COMPARISON])
def test_the_list_routes_skip_and_flag_an_invalid_body(
    sessions: sessionmaker[Session], path: str
) -> None:
    good = seed(sessions, [B44, B1])
    bad = _seed_invalid(sessions)

    body = _get(path)

    flagged = body["invalid"]
    assert [entry["record_id"] for entry in flagged] == [bad]
    assert flagged[0]["concept_key"] == "7.7"
    assert BAD_BODY["title"] not in str({k: v for k, v in body.items() if k != "invalid"})
    assert set(good) <= _record_ids({k: v for k, v in body.items() if k != "invalid"})
    assert bad not in _record_ids({k: v for k, v in body.items() if k != "invalid"})


@pytest.mark.parametrize("path", [CATALOGUE, COMPARISON])
def test_no_invalid_body_flags_nothing(sessions: sessionmaker[Session], path: str) -> None:
    seed(sessions, [B44])
    assert _get(path)["invalid"] == []


def test_the_detail_of_an_invalid_body_is_a_clear_error(sessions: sessionmaker[Session]) -> None:
    [good] = seed(sessions, [B44])
    bad = _seed_invalid(sessions)
    api = client()

    response = api.get(record_path(bad), headers=admin())

    assert response.status_code in {409, 422}, response.text
    assert (
        str(bad) in response.json()["detail"]
        if isinstance(response.json()["detail"], str)
        else str(bad) in response.text
    )
    assert "invalid" in response.text.lower()
    # The anchor: a valid record's detail is served.
    assert api.get(record_path(good), headers=admin()).status_code == 200
