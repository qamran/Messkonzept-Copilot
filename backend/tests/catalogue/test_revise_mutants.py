"""MKC-288 mutation pass (test agent): the gaps the first run left open.

Each test is green on the development agent's code and red against the named mutant (the
list is in `handoff/lane-a.md`, section "Mutation pass (MKC-288)").
"""

import threading
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.catalogue.revise import (
    catalogue_rows,
    committed,
    history,
    normal,
    record_path,
    revise,
    reviser,
    revision_path,
    row,
)
from tests.extraction.conftest import A4, Text, layout_pdf
from tests.extraction.diagrams import LEGEND, PAGES, PV_PAGE, concept_page, legend_page
from tests.extraction.validation import LBS_NOT_PRINTED, OTHER_VALID, Z1, lbs, lbs_bullet, meter
from tests.review.desk import Desk, client

AT = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)


def _setup(sessions: sessionmaker[Session]) -> tuple[Desk, Any, int]:
    desk = Desk(sessions)
    return desk, client(desk.store), committed(desk)


def test_a_revision_waits_for_the_row_lock_and_checks_the_hash_again(
    sessions: sessionmaker[Session],
) -> None:
    """H2, H3: the hash is compared again under `FOR UPDATE`. Another writer holds the row
    and changes its hash; the revision read the old hash before the lock, waits for the
    writer's commit and is then refused 412, with no history row."""
    desk, api, record_id = _setup(sessions)
    seen = f'"{row(sessions, record_id)["body_hash"]}"'
    answer: dict[str, Any] = {}

    def post() -> None:
        answer["response"] = revise(api, record_id, normal(desk.body("Konzept 3 (late)")),
                                    if_match=seen)  # fmt: skip

    writer = sessions()
    worker = threading.Thread(target=post, daemon=True)
    try:
        writer.execute(select(Messkonzept.id).where(Messkonzept.id == record_id).with_for_update())
        writer.execute(
            update(Messkonzept).where(Messkonzept.id == record_id).values(body_hash="9" * 64)
        )
        worker.start()
        worker.join(timeout=3.0)
        writer.commit()
    finally:
        writer.close()
    worker.join(timeout=30.0)
    assert not worker.is_alive()
    assert answer["response"].status_code == 412, answer["response"].text
    assert history(sessions, record_id) == []
    assert row(sessions, record_id)["body_hash"] == "9" * 64


def test_a_revision_clears_the_decision_and_the_history_keeps_it(
    sessions: sessionmaker[Session],
) -> None:
    """H18: the new body has no queue decision (decision 140 (3)); the replaced row's is kept."""
    desk, api, record_id = _setup(sessions)
    decided = row(sessions, record_id)["decision_id"]
    assert decided is not None
    assert (
        revise(api, record_id, normal(desk.body("Konzept 3 (r)")), sessions=sessions).status_code
        == 200
    )
    assert row(sessions, record_id)["decision_id"] is None
    assert [h["decision_id"] for h in history(sessions, record_id)] == [decided]


def test_the_detail_shows_only_the_record_s_own_history(sessions: sessionmaker[Session]) -> None:
    """H49: two revised records; each detail lists only its own earlier body."""
    desk = Desk(sessions)
    api = client(desk.store)
    first = committed(desk, "Konzept 3", "3")
    second = committed(desk, "Konzept 3.1", "3.1")
    for record_id in (first, second):
        body = normal(desk.body(f"Konzept 3 (r{record_id})"))
        assert revise(api, record_id, body, sessions=sessions).status_code == 200
    for record_id in (first, second):
        shown = api.get(record_path(record_id), headers=reviser()).json()
        assert len(shown["history"]) == 1
        assert [h["body_hash"] for h in shown["history"]] == [
            h["body_hash"] for h in history(sessions, record_id)
        ]


def test_a_stale_hash_is_412_before_the_body_is_checked(sessions: sessionmaker[Session]) -> None:
    """H1: the record and its hash come first (the module's step 1): a stale `If-Match` with
    a body `validate_draft` would refuse is 412, not 422."""
    desk, api, record_id = _setup(sessions)
    wrong = desk.body("Konzept 3", lbs=[lbs(OTHER_VALID)])
    stale = revise(api, record_id, wrong, if_match=f'"{"0" * 64}"')
    assert stale.status_code == 412, stale.text
    fresh = revise(api, record_id, wrong, sessions=sessions)
    assert fresh.status_code == 422, fresh.text
    assert LBS_NOT_PRINTED in [f["code"] for f in fresh.json()["detail"]["errors"]]


def test_a_weak_or_empty_if_match(sessions: sessionmaker[Session]) -> None:
    """A2, A5: a weak tag `W/"<hash>"` is the same hash; an empty one is no `If-Match` (428)."""
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    body = normal(desk.body("Konzept 3 (weak)"))
    empty = revise(api, record_id, body, if_match='""')
    assert empty.status_code == 428, empty.text
    assert catalogue_rows(sessions) == before
    weak = revise(api, record_id, body, if_match=f'W/"{before[0]["body_hash"]}"')
    assert weak.status_code == 200, weak.text


def test_a_revision_request_with_another_field_is_refused(
    sessions: sessionmaker[Session],
) -> None:
    """A9: the request is `{"body": ...}` only (`extra="forbid"`); an approval field next to
    the body is refused, never ignored."""
    desk, api, record_id = _setup(sessions)
    before = catalogue_rows(sessions)
    headers = {**reviser(), "If-Match": f'"{before[0]["body_hash"]}"'}
    body = normal(desk.body("Konzept 3 (r)"))
    refused = api.post(revision_path(record_id), headers=headers,
                       json={"body": body, "approved_by": "someone_else"})  # fmt: skip
    assert refused.status_code == 422, refused.text
    assert catalogue_rows(sessions) == before
    assert (
        api.post(revision_path(record_id), headers=headers, json={"body": body}).status_code == 200
    )


# --- the key check: each field's two allowed values ----------------------------------------


def _imported(desk: Desk, body: dict[str, Any], concept_key: str = "3") -> int:
    """A record as `mkc catalogue import` stores it (no item, no decision); `body` as given."""
    with desk.sessions.begin() as session:
        found = Messkonzept(
            document_hash=desk.digest, concept_key=concept_key, body=body,
            body_hash=body_hash(body), approved_by="user_importer", approved_at=AT,
        )  # fmt: skip
        session.add(found)
        session.flush()
        return found.id


def test_a_body_may_name_the_record_s_own_key_when_the_stored_body_does_not(
    sessions: sessionmaker[Session],
) -> None:
    """H28, H31, H37: a stored body without `number` and `operator` (invalid, decision 141)
    is revised with the record's concept key and its document's operator."""
    desk = Desk(sessions)
    broken = {"title": "Synthetic broken record", "source": {"document": desk.digest, "page": 3}}
    record_id = _imported(desk, broken)
    response = revise(client(desk.store), record_id, desk.body("Konzept 3"), sessions=sessions)
    assert response.status_code == 200, response.text


def test_a_body_may_keep_the_number_and_operator_of_the_body_it_replaces(
    sessions: sessionmaker[Session],
) -> None:
    """H29, H30: the stored body's own `number` and `operator` may stay, also where they
    differ from the concept key and the document's operator; a third value is refused."""
    desk = Desk(sessions)
    stored = normal(desk.body("Konzept 3", operator="berlin-as-imported"))
    record_id = _imported(desk, stored, concept_key="K3")
    api = client(desk.store)
    kept = revise(api, record_id, desk.body("Konzept 3 (kept)", operator="berlin-as-imported"),
                  sessions=sessions)  # fmt: skip
    assert kept.status_code == 200, kept.text
    other = revise(api, record_id, desk.body("Konzept 3", number="4"), sessions=sessions)
    assert other.status_code == 422, other.text
    assert [f["code"] for f in other.json()["detail"]["errors"]] == ["record_key_mismatch"]


# --- the check: warnings, and a committed record's region ----------------------------------


def test_warnings_alone_do_not_refuse_a_revision(sessions: sessionmaker[Session]) -> None:
    """H23b: only `validate_draft`'s errors refuse; two meters at the grid connection is the
    warning `root_count`."""
    desk, api, record_id = _setup(sessions)
    two_roots = desk.body("Konzept 3 (two roots)",
                          meters=[Z1, meter("Z2", "Erzeugung", ["Einspeisung"], None)])  # fmt: skip
    response = revise(api, record_id, two_roots, sessions=sessions)
    assert response.status_code == 200, response.text


SIDE_PDF = layout_pdf(
    [
        [Text(72, 72, "Netz Musterstadt GmbH Messkonzepte", 14)],
        legend_page(LEGEND),
        [*concept_page(*PAGES[PV_PAGE]), Text(72, 790, lbs_bullet(), 10)],
    ],
    A4,
)
"""Concept 3 on page 3 with its LBS bullet printed below the segmenter's box (BBOX ends at
760 pt): on the page, not in the item's region."""


def test_a_committed_record_is_checked_against_its_item_s_region(
    sessions: sessionmaker[Session],
) -> None:
    """H41: a record with an item is checked against the item's region, not the whole page:
    a code printed on the page but outside the region is `lbs_not_printed`. The same body on
    an imported record (whole page, decision 140 (1)) is served."""
    desk = Desk(sessions, pdf=SIDE_PDF)
    api = client(desk.store)
    record_id = committed(desk)
    refused = revise(api, record_id, desk.body("Konzept 3 (r)"), sessions=sessions)
    assert refused.status_code == 422, refused.text
    assert LBS_NOT_PRINTED in [f["code"] for f in refused.json()["detail"]["errors"]]
    imported = _imported(desk, normal(desk.body("Konzept 3")), concept_key="3-imported")
    served = revise(api, imported, desk.body("Konzept 3 (r)"), sessions=sessions)
    assert served.status_code == 200, served.text


# --- the detail ------------------------------------------------------------------------------


def test_the_detail_history_carries_each_stamp_in_its_field(
    sessions: sessionmaker[Session],
) -> None:
    """H52, H53: `approved_at` is the earlier approval, `revised_at` the revision."""
    desk, api, record_id = _setup(sessions)
    assert (
        revise(api, record_id, normal(desk.body("Konzept 3 (r)")), sessions=sessions).status_code
        == 200
    )
    [stored] = history(sessions, record_id)
    assert stored["approved_at"] != stored["revised_at"]
    [shown] = api.get(record_path(record_id), headers=reviser()).json()["history"]
    assert datetime.fromisoformat(shown["approved_at"]) == stored["approved_at"]
    assert datetime.fromisoformat(shown["revised_at"]) == stored["revised_at"]


def test_the_409_of_an_invalid_body_names_the_hash_a_revision_needs(
    sessions: sessionmaker[Session],
) -> None:
    """A15: the detail's 409 carries the stored `body_hash` for the revision's `If-Match`."""
    desk = Desk(sessions)
    broken = {"operator": desk.operator_id, "number": "3", "title": "Synthetic broken record"}
    record_id = _imported(desk, broken)
    response = client(desk.store).get(record_path(record_id), headers=reviser())
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["body_hash"] == body_hash(broken)
    assert response.json()["detail"]["record_id"] == record_id


def test_the_list_flags_an_invalid_body_with_its_document(sessions: sessionmaker[Session]) -> None:
    """A20: the `invalid` entry names the record's document (its `document_hash`)."""
    desk = Desk(sessions)
    broken = {"operator": desk.operator_id, "number": "3", "title": "Synthetic broken record"}
    record_id = _imported(desk, broken)
    listed = client(desk.store).get("/api/catalogue", headers=reviser()).json()["invalid"]
    assert listed == [{"record_id": record_id, "concept_key": "3", "document": desk.digest}]
