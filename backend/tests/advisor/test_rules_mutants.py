"""MKC-37 mutation pass (test agent): rule-row and rule-table cases no earlier test pinned.

- a blank title, a blank verifier on any row, `edited` or a review reason on a row that was
  never in review are refused;
- the table keeps a row's review reason and its `edited` flag;
- the table refuses a status outside the four (migration 0020's check constraint).
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.rules import Rule, RuleBody, load_rules, sync_rules, verify_rule
from tests.advisor.scenarios import R_PV
from tests.advisor.test_rules_db import PENDING, body_of, sessions

__all__ = ["sessions"]

AT = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)


def raw(rule: Rule, **changes: Any) -> dict[str, Any]:
    return rule.model_dump() | changes


def test_a_blank_title_is_refused() -> None:
    body = R_PV.model_dump(include={"title", "when", "lbs", "concept"})
    with pytest.raises(ValidationError):
        RuleBody.model_validate(body | {"title": "   "})


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"verified_by": "  "}, id="blank-verifier"),
        pytest.param({"edited": True}, id="edited"),
        pytest.param({"review_reason": "checker: no"}, id="review-reason"),
    ],
)
def test_a_derived_row_refuses(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Rule.model_validate(raw(R_PV, **changes))


def test_the_table_keeps_the_review_reason(sessions: sessionmaker[Session]) -> None:
    reasoned = PENDING.model_copy(update={"review_reason": "checker: the page is silent"})
    with sessions.begin() as session:
        sync_rules(session, [reasoned])
    with sessions() as session:
        assert load_rules(session)[0].review_reason == "checker: the page is silent"


def test_the_table_keeps_the_edited_flag(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [PENDING])
    with sessions.begin() as session:
        verify_rule(session, "bezug", body_of(PENDING, title="Corrected"), "user_admin_1", AT)
    with sessions() as session:
        stored = load_rules(session)[0]

    assert stored.edited is True
    assert stored.title == "Corrected"


def test_the_table_refuses_an_unknown_status(sessions: sessionmaker[Session]) -> None:
    insert = text(
        "insert into advisor_rule (id, status, body, provenance, edited)"
        " values ('x', 'approved', '{}', '{}', false)"
    )
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.execute(insert)
