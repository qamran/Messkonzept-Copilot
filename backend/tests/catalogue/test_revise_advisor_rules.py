"""MKC-288 ruling: a revision does not touch the advisor's rule table (lane B's, MKC-37).

There is no auto-sync: the runbook says to run `mkc advisor rules sync` after a revision.
The rows (every column) are the same before and after, and the sync is never called.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import AdvisorRule
from tests.catalogue.revise import committed, revise
from tests.review.desk import Desk, client


def _rules(sessions: sessionmaker[Session]) -> list[dict[str, Any]]:
    with sessions() as session:
        rows = session.scalars(select(AdvisorRule).order_by(AdvisorRule.id)).all()
        return [{c.name: getattr(r, c.name) for c in AdvisorRule.__table__.columns} for r in rows]


def test_a_revision_leaves_the_advisor_rules_alone(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    with engine.begin() as conn:
        conn.execute(text("truncate advisor_rule"))
    try:
        _check_untouched(sessions, monkeypatch)
    finally:  # the synthetic rule rows never reach another test
        with engine.begin() as conn:
            conn.execute(text("truncate advisor_rule"))


def _check_untouched(sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> None:
    desk = Desk(sessions)
    record_id = committed(desk)
    with sessions.begin() as session:
        for rule_id, concept_key, status in (("derived-3", "3", "derived"),
                                             ("human-3", "3", "human_verified")):  # fmt: skip
            session.add(
                AdvisorRule(
                    id=rule_id, concept_key=concept_key, status=status,
                    body={"title": "synthetic rule", "lbs": "9992000000133"},
                    provenance={"sources": ["synthetic"]}, edited=False,
                    verified_by="user_admin_1" if status == "human_verified" else None,
                    verified_at=datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
                    if status == "human_verified" else None,
                )
            )  # fmt: skip
    before = _rules(sessions)

    def no_sync(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("a revision ran the advisor's rule sync")

    import mkc.advisor.rules as rules

    monkeypatch.setattr(rules, "sync_rules", no_sync)
    response = revise(client(desk.store), record_id, desk.body("Konzept 3 (revised)"),
                      sessions=sessions)  # fmt: skip

    assert response.status_code == 200, response.text  # the anchor: the revision happened
    assert _rules(sessions) == before
