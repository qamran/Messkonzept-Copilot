"""MKC-288, the coordinator's rulings on the test agent's open points (decision 140).

(1) An imported record has no item, so no task names its region: `check_draft` checks the
    revised body against the whole page of the body's own `source.page` in the record's
    document (never an empty region, which would refuse every label). A page the document
    does not have is a 422, never 500.
(2) A body whose `operator`, `number` or `source.document` disagree with the record's key or
    document is refused (422, nothing changes). Each may keep the value of the body it
    replaces: the 19 Berlin records name their document by the operator id, as the
    extractor wrote it.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.catalogue.revise import catalogue_rows, committed, history, normal, revise, reviser
from tests.extraction.validation import G_ON_Z2, LABEL_MISSING, meter
from tests.review.desk import Desk, client

AT = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)


def _imported(desk: Desk, body: dict[str, Any]) -> int:
    """A record as `mkc catalogue import` stores it: no item, no decision."""
    stored = normal(body)
    with desk.sessions.begin() as session:
        row = Messkonzept(
            document_hash=desk.digest, concept_key="3", body=stored,
            body_hash=body_hash(stored), approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        return row.id


def _unchanged(sessions: sessionmaker[Session], before: list[dict[str, Any]]) -> None:
    assert catalogue_rows(sessions) == before
    assert history(sessions) == []


def _codes(response: Any) -> list[str]:
    return [finding["code"] for finding in response.json()["detail"]["errors"]]


# --- (1) an imported record is checked against its body's page -----------------------------


def test_an_imported_record_is_checked_against_the_page_of_its_source(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    record_id = _imported(desk, desk.body("Konzept 3"))
    api = client(desk.store)
    before = catalogue_rows(sessions)

    unprinted = desk.body(
        "Konzept 3",
        meters=[meter("Z7", "Zweirichtung", ["Bezug", "Einspeisung"], None),
                meter("Z2", "Erzeugung", ["Einspeisung"], "Z7")],
        components=[G_ON_Z2],
    )  # fmt: skip
    refused = revise(api, record_id, unprinted, sessions=sessions)
    assert refused.status_code == 422, refused.text
    assert LABEL_MISSING in _codes(refused)
    _unchanged(sessions, before)

    # Z1, Z2 and G are printed on page 3: an empty region would refuse them too.
    good = revise(api, record_id, desk.body("Konzept 3 (revised)"), sessions=sessions)
    assert good.status_code == 200, good.text
    [earlier] = history(sessions, record_id)
    assert earlier["item_id"] is None and earlier["decision_id"] is None


def test_an_imported_record_on_a_page_the_document_lacks_is_422(
    sessions: sessionmaker[Session],
) -> None:
    desk = Desk(sessions)
    record_id = _imported(desk, desk.body("Konzept 3"))
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3", source={"document": desk.digest, "page": 99})
    response = revise(client(desk.store), record_id, body, sessions=sessions)
    assert response.status_code == 422, response.text
    assert _codes(response) == ["page_not_in_document"]
    _unchanged(sessions, before)


# --- (2) the body keeps the record's key and document ---------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"number": "12"},
        {"operator": "netze-bw"},
        {"source": {"document": "f" * 64, "page": 3}},
    ],
    ids=["number", "operator", "document"],
)
def test_a_body_for_another_key_or_document_is_refused(
    sessions: sessionmaker[Session], change: dict[str, Any]
) -> None:
    desk = Desk(sessions)
    record_id = committed(desk)
    api = client(desk.store)
    before = catalogue_rows(sessions)

    response = revise(api, record_id, desk.body("Konzept 3", **change), sessions=sessions)

    assert response.status_code == 422, response.text
    assert _codes(response) == ["record_key_mismatch"]
    _unchanged(sessions, before)
    assert revise(api, record_id, desk.body("Konzept 3 (ok)"), sessions=sessions).status_code == 200


def test_a_body_may_keep_the_document_name_of_the_body_it_replaces(
    sessions: sessionmaker[Session],
) -> None:
    """The Berlin records' `source.document` is the operator id (as the extractor wrote it);
    a revision that keeps it is served, one that names a third document is not."""
    desk = Desk(sessions)
    as_extracted = {"document": desk.operator_id, "page": 3}
    record_id = _imported(desk, desk.body("Konzept 3", source=as_extracted))
    api = client(desk.store)

    kept = revise(api, record_id, desk.body("Konzept 3 (kept)", source=as_extracted),
                  sessions=sessions)  # fmt: skip
    assert kept.status_code == 200, kept.text
    other = revise(api, record_id, desk.body("Konzept 3", source={"document": "x", "page": 3}),
                   sessions=sessions)  # fmt: skip
    assert other.status_code == 422, other.text
    assert _codes(other) == ["record_key_mismatch"]


# --- decision 141: a revision replaces an invalid stored body --------------------------------


def test_a_revision_replaces_an_invalid_stored_body(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    with sessions.begin() as session:
        row = Messkonzept(
            document_hash=desk.digest, concept_key="3", body={"operator": desk.operator_id,
            "number": "3", "title": "Synthetic broken record"}, body_hash="e" * 64,
            approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        record_id = row.id
    api = client(desk.store)
    assert api.get("/api/catalogue", headers=reviser()).json()["invalid"] != []

    response = revise(api, record_id, desk.body("Konzept 3"), if_match=f'"{"e" * 64}"')

    assert response.status_code == 200, response.text
    listed = api.get("/api/catalogue", headers=reviser()).json()
    assert listed["invalid"] == [] and "Konzept 3" in str(listed["operators"])


@pytest.mark.parametrize(
    "stored_body",
    [
        {"number": ["3"], "title": "Synthetic broken record"},
        {"number": {"n": "3"}, "title": "Synthetic broken record"},
        {"operator": {"id": "x"}, "number": "3"},
        {"operator": ["x"], "number": "3"},
        {"source": {"document": ["a"], "page": 1}},
        {"source": {"document": {"d": "a"}, "page": 1}},
        {"source": ["not", "a", "dict"], "number": "3"},
        {"number": ["3"], "operator": {"id": "x"}, "source": {"document": ["a"]}},
    ],
)
def test_a_revision_repairs_a_stored_body_with_unhashable_key_values(
    sessions: sessionmaker[Session], stored_body: Any
) -> None:
    """Review B1 (PR #386): a list or an object in the stored body's `number`, `operator` or
    `source.document` (or a `source` that is not an object) never makes the revision answer
    500; such a stored value is no allowed value, so the record's own key decides (decision
    141)."""
    desk = Desk(sessions)
    with sessions.begin() as session:
        row = Messkonzept(
            document_hash=desk.digest, concept_key="3", body=stored_body, body_hash="e" * 64,
            approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(row)
        session.flush()
        record_id = row.id
    api = client(desk.store)

    response = revise(api, record_id, desk.body("Konzept 3"), if_match=f'"{"e" * 64}"')

    assert response.status_code == 200, response.text
    assert len(history(sessions, record_id)) == 1
