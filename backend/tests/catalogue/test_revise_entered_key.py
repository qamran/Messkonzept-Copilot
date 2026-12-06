"""MKC-488 item 1 (lane brief ruling B1; PR #480 review comments 7426434797, 7427020886):
a record whose stored key fields can't be read is revised in `/review` with a key the
reviewer enters, and the server checks that key.

The stored shapes are the ones the ticket lists (PR #386 round 1): a string body, a list
body, `number: ["3"]`, an object `operator`, `source: 5`. Pinned (test agent's red tests):

- The entered key is checked by the existing revision key check (decision 140 (2)):
  `number` = the record's `concept_key`, `operator` = the record's document's operator,
  `source.document` = the record's `document_hash`. An unreadable stored value is no allowed
  value, so the record's own key decides. Right key: 200, one history row. A wrong number,
  operator or document: 422 `record_key_mismatch`, nothing changed. Both for an imported
  record (no item) and a committed one (with an item). Most of these are guards (green
  before MKC-488): they pin that the key check already serves the editable key.
- The page is part of the entered key (ruling B1). An imported record's page must be in its
  document (decision 140 (1), unchanged). A committed record's page must be the page of its
  item's task (the region `validate_draft` reads): another page of the same document is
  refused with 422 and nothing changes (red: today the body's page is never compared for a
  record with an item, so a mistyped page would be stored).
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from tests.catalogue.revise import catalogue_rows, committed, history, normal, revise
from tests.review.desk import BERLIN, Desk, client

AT = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
STORED_HASH = "e" * 64
IF_MATCH = f'"{STORED_HASH}"'


def _shapes(digest: str) -> list[Any]:
    source = {"document": digest, "page": 3}
    return [
        "a string",
        ["a", "list"],
        {"operator": BERLIN, "number": ["3"], "title": "x", "source": source},
        {"operator": {"id": "x"}, "number": "3", "title": "x", "source": source},
        {"operator": BERLIN, "number": "3", "title": "x", "source": 5},
    ]


SHAPE_IDS = ["string-body", "list-body", "list-number", "object-operator", "number-source"]


def _imported(desk: Desk, stored: Any) -> int:
    """An imported record (no item) whose stored body is `stored`."""
    with desk.sessions.begin() as session:
        row = Messkonzept(
            document_hash=desk.digest, concept_key="3", body=stored, body_hash=STORED_HASH,
            approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        return row.id


def _committed(desk: Desk, stored: Any) -> int:
    """A record committed the product's way (with an item), then its body made `stored`."""
    record_id = committed(desk)
    with desk.sessions.begin() as session:
        session.execute(
            update(Messkonzept)
            .where(Messkonzept.id == record_id)
            .values(body=stored, body_hash=STORED_HASH)
        )
    return record_id


SEEDS = {"imported": _imported, "committed": _committed}


def _codes(response: Any) -> list[str]:
    return [finding["code"] for finding in response.json()["detail"]["errors"]]


@pytest.mark.parametrize("kind", list(SEEDS))
@pytest.mark.parametrize("index", range(5), ids=SHAPE_IDS)
def test_the_right_entered_key_revises_an_unreadable_record(
    sessions: sessionmaker[Session], index: int, kind: str
) -> None:
    desk = Desk(sessions)
    record_id = SEEDS[kind](desk, _shapes(desk.digest)[index])
    entered = desk.body("Konzept 3 (repaired)")  # number 3, the document's operator and hash

    response = revise(client(desk.store), record_id, entered, if_match=IF_MATCH)

    assert response.status_code == 200, response.text
    assert response.json()["body"] == normal(entered)
    assert len(history(sessions, record_id)) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"number": "12"},
        {"operator": "netze-bw"},
        {"source": {"document": "f" * 64, "page": 3}},
    ],
    ids=["number", "operator", "document"],
)
@pytest.mark.parametrize("index", range(5), ids=SHAPE_IDS)
def test_a_wrong_entered_key_is_refused_and_changes_nothing(
    sessions: sessionmaker[Session], index: int, change: dict[str, Any]
) -> None:
    desk = Desk(sessions)
    record_id = _imported(desk, _shapes(desk.digest)[index])
    before = catalogue_rows(sessions)

    response = revise(client(desk.store), record_id, desk.body("Konzept 3", **change),
                      if_match=IF_MATCH)  # fmt: skip

    assert response.status_code == 422, response.text
    assert _codes(response) == ["record_key_mismatch"]
    assert catalogue_rows(sessions) == before
    assert history(sessions) == []


@pytest.mark.parametrize("index", range(5), ids=SHAPE_IDS)
def test_a_committed_record_refuses_a_page_other_than_its_items(
    sessions: sessionmaker[Session], index: int
) -> None:
    """Page 1 is in the document (decision 140 (1) would pass it for an imported record),
    but the record's item names page 3: a mistyped page is never stored."""
    desk = Desk(sessions)
    record_id = _committed(desk, _shapes(desk.digest)[index])
    before = catalogue_rows(sessions)
    wrong_page = desk.body("Konzept 3", source={"document": desk.digest, "page": 1})

    response = revise(client(desk.store), record_id, wrong_page, if_match=IF_MATCH)

    assert response.status_code == 422, response.text
    assert catalogue_rows(sessions) == before
    assert history(sessions) == []


@pytest.mark.parametrize("index", range(5), ids=SHAPE_IDS)
def test_an_imported_record_refuses_a_page_its_document_lacks(
    sessions: sessionmaker[Session], index: int
) -> None:
    desk = Desk(sessions)
    record_id = _imported(desk, _shapes(desk.digest)[index])
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3", source={"document": desk.digest, "page": 99})

    response = revise(client(desk.store), record_id, body, if_match=IF_MATCH)

    assert response.status_code == 422, response.text
    assert _codes(response) == ["page_not_in_document"]
    assert catalogue_rows(sessions) == before
