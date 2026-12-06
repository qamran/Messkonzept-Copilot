"""MKC-488 item 1, the development agent's tests for rulings B6 and B7 (decisions 207, 208).

- B6 (decision 207): a committed record's revision may keep its item's page or the stored
  body's readable page; any other page is refused (`test_revise_entered_key.py`). Here: a
  committed record whose stored page is readable but not its item's page is still revised
  with that page, and with the item's page.
- B7 (decision 208): the record key (document hash, concept key) names no operator, so the
  allowed operators are the document row's, the stored body's and, for a committed record,
  its item's task `operator_id`. When none of them can be read (an imported record whose
  document has no `source_document` row and whose stored operator can't be read), the
  readable operator of another record of the same document is allowed; when there is none
  either, any registered operator (the `operator` table). A record is then never left
  without an allowed operator, so it never needs a script.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Messkonzept, Operator, SourceDocument
from tests.catalogue.revise import catalogue_rows, committed, history, revise
from tests.review.desk import BERLIN, Desk, client

AT = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
STORED_HASH = "e" * 64
IF_MATCH = f'"{STORED_HASH}"'
OTHER = "netze-bw"


def _store(sessions: sessionmaker[Session], record_id: int, body: Any) -> None:
    with sessions.begin() as session:
        session.execute(
            update(Messkonzept)
            .where(Messkonzept.id == record_id)
            .values(body=body, body_hash=STORED_HASH)
        )


def _imported(desk: Desk, stored: Any, concept_key: str = "3") -> int:
    with desk.sessions.begin() as session:
        row = Messkonzept(
            document_hash=desk.digest, concept_key=concept_key, body=stored,
            body_hash=STORED_HASH, approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        return row.id


def _without_document_row(desk: Desk) -> None:
    """The PDF stays in the store; the `source_document` row goes (`mkc catalogue import`)."""
    with desk.sessions.begin() as session:
        session.execute(delete(SourceDocument).where(SourceDocument.sha256 == desk.digest))


def _add_operator(sessions: sessionmaker[Session], operator_id: str) -> None:
    with sessions.begin() as session:
        session.add(
            Operator(id=operator_id, name=operator_id, voltage_level="NS",
                     url=f"https://{operator_id}.example/m.pdf")
        )  # fmt: skip


def _unreadable_operator(desk: Desk) -> dict[str, Any]:
    return {"operator": {"id": "x"}, "number": "3", "title": "x",
            "source": {"document": desk.digest, "page": 3}}  # fmt: skip


# --- B6: a committed record's page ---------------------------------------------------------


def test_a_committed_record_keeps_its_stored_readable_page(
    sessions: sessionmaker[Session],
) -> None:
    """The stored page (1) is readable but not the item's (3): the form shows it read-only,
    so a revision that keeps it is accepted (option (a)), not refused."""
    desk = Desk(sessions)
    record_id = committed(desk)
    _store(sessions, record_id, desk.body("Konzept 3", source={"document": desk.digest, "page": 1}))
    body = desk.body("Konzept 3 (kept page)", source={"document": desk.digest, "page": 1})

    response = revise(client(desk.store), record_id, body, if_match=IF_MATCH)

    assert response.status_code == 200, response.text
    assert len(history(sessions, record_id)) == 1


def test_a_committed_record_takes_its_items_page(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    record_id = committed(desk)
    _store(sessions, record_id, desk.body("Konzept 3", source={"document": desk.digest, "page": 1}))

    response = revise(client(desk.store), record_id, desk.body("Konzept 3 (item page)"),
                      if_match=IF_MATCH)  # fmt: skip

    assert response.status_code == 200, response.text


def test_a_refused_page_names_the_allowed_pages(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    record_id = committed(desk)
    _store(sessions, record_id, "a string")
    body = desk.body("Konzept 3", source={"document": desk.digest, "page": 2})

    response = revise(client(desk.store), record_id, body, if_match=IF_MATCH)

    assert response.status_code == 422, response.text
    errors = response.json()["detail"]["errors"]
    assert [e["code"] for e in errors] == ["record_key_mismatch"]
    assert "source.page 2" in errors[0]["message"] and "(3)" in errors[0]["message"]


# --- B7: the operator ----------------------------------------------------------------------


def test_a_committed_record_takes_its_items_operator(sessions: sessionmaker[Session]) -> None:
    """No document row and an unreadable stored operator: the item's task names it."""
    desk = Desk(sessions)
    record_id = committed(desk)
    _store(sessions, record_id, _unreadable_operator(desk))
    _without_document_row(desk)
    _add_operator(sessions, OTHER)

    accepted = revise(client(desk.store), record_id, desk.body("Konzept 3"), if_match=IF_MATCH)

    assert accepted.status_code == 200, accepted.text


def test_a_committed_record_refuses_another_operator_than_its_items(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    record_id = committed(desk)
    _store(sessions, record_id, _unreadable_operator(desk))
    _without_document_row(desk)
    _add_operator(sessions, OTHER)
    before = catalogue_rows(sessions)

    refused = revise(client(desk.store), record_id, desk.body("Konzept 3", operator=OTHER),
                     if_match=IF_MATCH)  # fmt: skip

    assert refused.status_code == 422, refused.text
    assert catalogue_rows(sessions) == before


def test_an_imported_record_takes_a_sibling_records_operator(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    _imported(desk, desk.body("Konzept 12", number="12"), concept_key="12")
    record_id = _imported(desk, _unreadable_operator(desk))
    _without_document_row(desk)
    _add_operator(sessions, OTHER)
    before = catalogue_rows(sessions)

    refused = revise(client(desk.store), record_id, desk.body("Konzept 3", operator=OTHER),
                     if_match=IF_MATCH)  # fmt: skip
    assert refused.status_code == 422, refused.text
    assert catalogue_rows(sessions) == before

    accepted = revise(client(desk.store), record_id, desk.body("Konzept 3"), if_match=IF_MATCH)
    assert accepted.status_code == 200, accepted.text


def test_an_imported_record_alone_takes_a_registered_operator(
    sessions: sessionmaker[Session],
) -> None:
    """No document row, no readable operator, no other record of the document: any operator
    of the `operator` table is allowed; an unknown one is refused."""
    desk = Desk(sessions)
    record_id = _imported(desk, _unreadable_operator(desk))
    _without_document_row(desk)
    _add_operator(sessions, OTHER)

    unknown = revise(client(desk.store), record_id, desk.body("Konzept 3", operator="nowhere"),
                     if_match=IF_MATCH)  # fmt: skip
    assert unknown.status_code == 422, unknown.text
    assert history(sessions) == []

    accepted = revise(client(desk.store), record_id, desk.body("Konzept 3", operator=OTHER),
                      if_match=IF_MATCH)  # fmt: skip
    assert accepted.status_code == 200, accepted.text


def test_a_document_row_wins_over_the_fallbacks(sessions: sessionmaker[Session]) -> None:
    """With a document row, only its operator (and the stored one) is allowed: a registered
    operator or a sibling's is not."""
    desk = Desk(sessions)
    with sessions.begin() as session:
        session.add(Operator(id=OTHER, name=OTHER, voltage_level="NS", url="https://x.example"))
    _imported(desk, desk.body("Konzept 12", number="12", operator=OTHER), concept_key="12")
    record_id = _imported(desk, _unreadable_operator(desk))

    refused = revise(client(desk.store), record_id, desk.body("Konzept 3", operator=OTHER),
                     if_match=IF_MATCH)  # fmt: skip

    assert refused.status_code == 422, refused.text
    assert BERLIN in refused.json()["detail"]["errors"][0]["message"]


def test_the_item_check_reads_the_task_leniently(sessions: sessionmaker[Session]) -> None:
    """An item task without a readable page or operator is no allowed value (never a 500)."""
    desk = Desk(sessions)
    record_id = committed(desk)
    _store(sessions, record_id, "a string")
    with sessions.begin() as session:
        item_id = session.get_one(Messkonzept, record_id).item_id
        session.execute(update(Item).where(Item.id == item_id).values(task={"page": "3"}))

    response = revise(client(desk.store), record_id, desk.body("Konzept 3"), if_match=IF_MATCH)

    assert response.status_code == 422, response.text
    assert "source.page" in response.text


def test_an_empty_operator_table_falls_back_to_the_allow_list(
    sessions: sessionmaker[Session],
) -> None:
    """A restored database (`mkc catalogue import` only) may have no `operator` row: the
    operators of the allow-list (`operators.yaml`, which a fetch would upsert) are allowed."""
    desk = Desk(sessions)
    record_id = _imported(desk, _unreadable_operator(desk))
    _without_document_row(desk)
    with sessions.begin() as session:
        session.execute(delete(SourceDocument))
        session.execute(delete(Operator))

    unknown = revise(client(desk.store), record_id, desk.body("Konzept 3", operator="nowhere"),
                     if_match=IF_MATCH)  # fmt: skip
    assert unknown.status_code == 422, unknown.text

    listed = desk.body("Konzept 3", operator="sachsennetze")
    accepted = revise(client(desk.store), record_id, listed, if_match=IF_MATCH)
    assert accepted.status_code == 200, accepted.text
