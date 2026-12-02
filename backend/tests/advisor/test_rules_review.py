"""MKC-37, coordinator ruling F (decision 110): a machine-verified row can be sent to review.

- `send_to_review(session, rule_id, requested_by, at) -> Rule`: only a `machine_verified` row
  (`NotReviewableError` otherwise; derived rows follow the catalogue); the row becomes
  `needs_review` with `review_requested_by` and `review_requested_at`; a blank requester is a
  `ValueError`, an unknown id `UnknownRuleError`.
- A sync never overwrites a row a human sent to review; `verify_rule` then verifies it in the
  same form and keeps the request.
- Rows bound to a concept keep `concept_key` through the table.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.rules import (
    NotReviewableError,
    Rule,
    RulesFileError,
    UnknownRuleError,
    load_rules,
    load_rules_file,
    send_to_review,
    sync_rules,
    verify_rule,
)
from tests.advisor.scenarios import R_BEZUG, R_PV, rule
from tests.advisor.test_rules_db import body_of, sessions

__all__ = ["sessions"]

AT = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
ADMIN = "user_admin_1"
MACHINE = rule(
    "pv-ueberschuss", R_PV.when.model_dump(), R_PV.lbs, status="machine_verified"
).model_copy(update={"concept_key": "musterstadt-netz:2"})


def requested(status: str = "needs_review", **changes: Any) -> dict[str, Any]:
    raw = MACHINE.model_dump() | {"status": status}
    return raw | {"review_requested_by": ADMIN, "review_requested_at": AT} | changes


def test_a_review_request_needs_who_and_when() -> None:
    assert Rule.model_validate(requested()).review_requested_by == ADMIN
    with pytest.raises(ValidationError):
        Rule.model_validate(requested(review_requested_by=None))
    with pytest.raises(ValidationError):
        Rule.model_validate(requested(review_requested_at=None))
    with pytest.raises(ValidationError):
        Rule.model_validate(requested(review_requested_by=" "))


@pytest.mark.parametrize("status", ["derived", "machine_verified"])
def test_only_rows_in_or_after_review_record_a_request(status: str) -> None:
    raw = requested(status)
    if status == "derived":
        raw["provenance"] = {"sources": ["x"]}
    with pytest.raises(ValidationError):
        Rule.model_validate(raw)


def test_the_file_refuses_a_row_sent_to_review(tmp_path: Path) -> None:
    path = tmp_path / "rules.yaml"
    row = Rule.model_validate(requested()).model_dump(mode="json")
    path.write_text(yaml.safe_dump({"rules": [row]}), encoding="utf-8")

    with pytest.raises(RulesFileError):
        load_rules_file(path)


def test_send_to_review(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [MACHINE])
    with sessions.begin() as session:
        pending = send_to_review(session, MACHINE.id, ADMIN, AT)

    assert pending.status == "needs_review"
    assert (pending.review_requested_by, pending.review_requested_at) == (ADMIN, AT)
    assert pending.provenance == MACHINE.provenance
    assert pending.concept_key == "musterstadt-netz:2"
    with sessions() as session:
        assert load_rules(session) == [pending]


@pytest.mark.parametrize("status", ["derived", "needs_review"])
def test_only_machine_verified_rows_are_sent(sessions: sessionmaker[Session], status: str) -> None:
    row = (
        R_BEZUG if status == "derived" else rule("bezug", {"pv": False}, R_BEZUG.lbs, status=status)
    )
    with sessions.begin() as session:
        sync_rules(session, [row])
    with sessions.begin() as session, pytest.raises(NotReviewableError):
        send_to_review(session, "bezug", ADMIN, AT)


def test_send_unknown_or_blank(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session, pytest.raises(UnknownRuleError):
        send_to_review(session, "no-such-rule", ADMIN, AT)
    with sessions.begin() as session:
        sync_rules(session, [MACHINE])
    with sessions.begin() as session, pytest.raises(ValueError):
        send_to_review(session, MACHINE.id, "  ", AT)
    with sessions() as session:
        assert load_rules(session)[0].status == "machine_verified"


def test_sync_keeps_a_row_sent_to_review(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        first = sync_rules(session, [MACHINE])
    with sessions.begin() as session:
        send_to_review(session, MACHINE.id, ADMIN, AT)
    with sessions.begin() as session:
        again = sync_rules(session, [MACHINE, R_BEZUG])
    with sessions() as session:
        rows = {r.id: r for r in load_rules(session)}

    assert (first.added, first.replaced, first.kept) == (1, 0, 0)
    assert (again.added, again.replaced, again.kept) == (1, 0, 1)
    assert rows[MACHINE.id].status == "needs_review"


def test_sync_refuses_a_row_sent_to_review(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session, pytest.raises(ValueError):
        sync_rules(session, [Rule.model_validate(requested())])


def test_a_row_sent_to_review_is_verified_in_the_same_form(
    sessions: sessionmaker[Session],
) -> None:
    with sessions.begin() as session:
        sync_rules(session, [MACHINE])
    with sessions.begin() as session:
        send_to_review(session, MACHINE.id, ADMIN, AT)
    with sessions.begin() as session:
        verified = verify_rule(session, MACHINE.id, body_of(MACHINE), "user_2", AT)

    assert verified.status == "human_verified"
    assert verified.verified_by == "user_2"
    assert verified.review_requested_by == ADMIN
    assert verified.edited is False
    assert verified.concept_key == MACHINE.concept_key
