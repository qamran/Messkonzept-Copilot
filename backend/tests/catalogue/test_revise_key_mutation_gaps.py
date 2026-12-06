"""MKC-488 mutation pass (test agent): gap tests in `mkc/harness/revise.py`.

- `_page` without its `bool` guard (mutant B01, survived): a stored `source.page` of JSON
  `true` counted as page 1, so a committed record accepted page 1 though its item names
  page 3 (decision 207).
- A stored `operator: ""` is no operator of the record: the fallbacks of decision 208 run,
  so the record is never left without an allowed operator. A guard: mutant B11 (`_text`
  accepting `""`) stays equivalent, since `_operators` also drops empty values.
"""

from datetime import UTC, datetime

from sqlalchemy import delete, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept, SourceDocument
from tests.catalogue.revise import catalogue_rows, committed, history, revise
from tests.review.desk import BERLIN, Desk, client

AT = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
STORED_HASH = "e" * 64
IF_MATCH = f'"{STORED_HASH}"'


def test_a_stored_page_of_true_is_no_page(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    record_id = committed(desk)  # its item names page 3
    stored = {"number": ["3"], "source": {"document": desk.digest, "page": True}}
    with sessions.begin() as session:
        session.execute(
            update(Messkonzept)
            .where(Messkonzept.id == record_id)
            .values(body=stored, body_hash=STORED_HASH)
        )
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3", source={"document": desk.digest, "page": 1})

    response = revise(client(desk.store), record_id, body, if_match=IF_MATCH)

    assert response.status_code == 422, response.text
    assert [e["code"] for e in response.json()["detail"]["errors"]] == ["record_key_mismatch"]
    assert catalogue_rows(sessions) == before
    assert history(sessions) == []


def test_an_empty_stored_operator_falls_back_to_a_registered_operator(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    stored = {"operator": "", "number": "3", "title": "x",
              "source": {"document": desk.digest, "page": 3}}  # fmt: skip
    with sessions.begin() as session:
        row = Messkonzept(
            document_hash=desk.digest, concept_key="3", body=stored, body_hash=STORED_HASH,
            approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        record_id = row.id
        session.execute(delete(SourceDocument).where(SourceDocument.sha256 == desk.digest))

    response = revise(client(desk.store), record_id, desk.body("Konzept 3 (repaired)"),
                      if_match=IF_MATCH)  # fmt: skip

    assert response.status_code == 200, response.text
    assert response.json()["body"]["operator"] == BERLIN
    assert len(history(sessions, record_id)) == 1
