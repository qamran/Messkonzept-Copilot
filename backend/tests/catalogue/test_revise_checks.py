"""MKC-288: what refuses a revision, and that a refusal changes nothing.

Admin only (401, 403). `If-Match` on the current `body_hash` (428 without, 412 stale). The
body passes the schema, the facts-only rule and `validate_draft` as a commit does (422); the
PDF must be there (503). A missing record is 404. Every negative check has a positive anchor
in the same test, so a missing route never passes. Pinned names: `tests/catalogue/revise.py`.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from tests.catalogue.revise import (
    catalogue_rows,
    committed,
    history,
    record_path,
    revise,
    reviser,
)
from tests.extraction.conftest import MemoryStore
from tests.extraction.validation import LBS_NOT_PRINTED, OTHER_VALID, lbs
from tests.review.desk import Desk, client

DATA_URI = "data:image/png;base64,iVBORw0KGgo"


def _setup(sessions: sessionmaker[Session]) -> tuple[Desk, Any, int]:
    desk = Desk(sessions)
    return desk, client(desk.store), committed(desk)


def _unchanged(sessions: sessionmaker[Session], before: list[dict[str, Any]]) -> None:
    assert catalogue_rows(sessions) == before
    assert history(sessions) == []


# --- access and preconditions -------------------------------------------------------------


@pytest.mark.parametrize("role", [None, "member"])
def test_a_revision_needs_an_admin(sessions: sessionmaker[Session], role: str | None) -> None:
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3 (revised)")
    seen = f'"{before[0]["body_hash"]}"'

    anonymous = revise(api, record_id, body, if_match=seen, headers={})
    assert anonymous.status_code == 401, anonymous.text
    forbidden = revise(api, record_id, body, if_match=seen, headers=reviser(role))
    assert forbidden.status_code == 403, forbidden.text
    assert api.get(record_path(record_id)).status_code == 401
    assert api.get(record_path(record_id), headers=reviser(role)).status_code == 403
    _unchanged(sessions, before)
    # The anchor: the same request as an admin is served.
    assert revise(api, record_id, body, if_match=seen).status_code == 200


def test_a_revision_without_if_match_is_refused(sessions: sessionmaker[Session]) -> None:
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3 (revised)")
    response = revise(api, record_id, body, if_match=False)
    assert response.status_code == 428, response.text
    _unchanged(sessions, before)
    assert revise(api, record_id, body, sessions=sessions).status_code == 200


def test_a_stale_if_match_is_412_and_changes_nothing(sessions: sessionmaker[Session]) -> None:
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3 (revised)")
    response = revise(api, record_id, body, if_match=f'"{"0" * 64}"')
    assert response.status_code == 412, response.text
    _unchanged(sessions, before)
    assert revise(api, record_id, body, sessions=sessions).status_code == 200


def test_a_revision_of_a_missing_record_is_404(sessions: sessionmaker[Session]) -> None:
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3 (revised)")
    missing = revise(api, record_id + 1000, body, if_match=f'"{before[0]["body_hash"]}"')
    assert missing.status_code == 404, missing.text
    assert api.get(record_path(record_id + 1000), headers=reviser()).status_code == 404
    _unchanged(sessions, before)
    assert api.get(record_path(record_id), headers=reviser()).status_code == 200
    assert revise(api, record_id, body, sessions=sessions).status_code == 200


# --- the body's checks ----------------------------------------------------------------------


def test_a_body_that_fails_the_schema_is_refused(sessions: sessionmaker[Session]) -> None:
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    bad_bodies = [
        desk.body("Konzept 3", meters=[]),  # a concept needs a meter
        desk.body("Konzept 3", status="approved"),  # an approval field (extra="forbid")
        desk.body("Konzept 3", source={"document": desk.digest, "page": 0}),
    ]
    for bad in bad_bodies:
        response = revise(api, record_id, bad, sessions=sessions)
        assert response.status_code == 422, (bad, response.text)
        # FastAPI's own shape: the page shows it at its field (`loc` body, body, <field>...)
        assert [e["loc"][:2] for e in response.json()["detail"]] == [["body", "body"]] * len(
            response.json()["detail"]
        ), response.text
        _unchanged(sessions, before)
    assert revise(api, record_id, desk.body("Konzept 3 (ok)"), sessions=sessions).status_code == 200


def test_a_body_with_validation_errors_is_refused(sessions: sessionmaker[Session]) -> None:
    """`validate_draft`'s code-only rules (MKC-28) run on the revised body, as on an edit: a
    valid Codeliste code the region does not print, marked `stated`, is `lbs_not_printed`."""
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    wrong = desk.body("Konzept 3", lbs=[lbs(OTHER_VALID)])
    response = revise(api, record_id, wrong, sessions=sessions)
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]  # as a queue edit's refusal: {message, errors}
    assert isinstance(detail["message"], str) and detail["message"]
    assert LBS_NOT_PRINTED in [finding["code"] for finding in detail["errors"]]
    _unchanged(sessions, before)
    right = desk.body("Konzept 3 (checked)", lbs=[lbs()])
    assert revise(api, record_id, right, sessions=sessions).status_code == 200


@pytest.mark.parametrize("bad", [DATA_URI, "A" * 2_100], ids=["data-uri", "text-block"])
def test_a_body_that_is_not_facts_only_is_refused(
    sessions: sessionmaker[Session], bad: str
) -> None:
    """Decision 104: a record must stay exportable."""
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    response = revise(api, record_id, desk.body(bad), sessions=sessions)
    assert response.status_code == 422, response.text
    _unchanged(sessions, before)
    assert revise(api, record_id, desk.body("Konzept 3 (ok)"), sessions=sessions).status_code == 200


def test_a_revision_without_the_source_document_is_refused(
    sessions: sessionmaker[Session],
) -> None:
    """`validate_draft` can't run without the PDF: refused (503, as a decision), never
    skipped; the PDF comes through `mkc.api.review.get_blob_store`."""
    desk = Desk(sessions)
    record_id = committed(desk)
    before = catalogue_rows(sessions)
    body = desk.body("Konzept 3 (revised)")
    response = revise(client(MemoryStore()), record_id, body, sessions=sessions)
    assert response.status_code == 503, response.text
    _unchanged(sessions, before)
    assert revise(client(desk.store), record_id, body, sessions=sessions).status_code == 200
