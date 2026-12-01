"""MKC-37: the verified rule table in the database, and matching against the catalogue.

Pinned (ruling 1: the rule table is verified in the product; the verified table is what
`match` uses):

- table `advisor_rule` (a new migration; the next free number from `main`);
- `mkc.advisor.rules.sync_rules(session, rules)`: adds the file's new rows, unverified; never
  overwrites a verified or edited row; refuses (`ValueError`) a row that carries a verifier;
- `mkc.advisor.rules.load_rules(session) -> list[Rule]`, ordered by id;
- `mkc.advisor.rules.verify_rule(session, rule_id, body: RuleBody, verified_by: str,
  at: datetime) -> Rule`: stores the body, sets `verified_by` and `verified_at`, keeps
  `id` and `provenance`; `edited` is true when the body differs from the drafted one; a blank
  verifier is a `ValueError`; an unknown id is `UnknownRuleError(LookupError)`;
- `mkc.advisor.match.load_concepts(session, operator_id) -> list[Concept]`: the approved
  catalogue records (`messkonzept`) whose body names `operator_id`;
- `mkc.advisor.match.match_site(session, facts, operator_id) -> MatchResult`: `match` over
  `load_rules` and `load_concepts`.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.match import load_concepts, match_site
from mkc.advisor.rules import (
    Rule,
    RuleBody,
    UnknownRuleError,
    load_rules,
    sync_rules,
    verify_rule,
)
from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.advisor.scenarios import (
    C1,
    C2,
    CATALOGUE,
    OPERATOR,
    OTHER_OPERATOR,
    R_BEZUG,
    R_PV,
    facts,
)

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
AT = datetime(2026, 12, 1, 11, 30, tzinfo=UTC)


@pytest.fixture
def sessions(database_env: URL) -> Iterator[sessionmaker[Session]]:
    """The test database at head, with the catalogue and the rule table emptied."""
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng: Engine = create_engine(database_env)
    with eng.begin() as conn:
        tables = ["messkonzept"]
        if conn.execute(text("select to_regclass('advisor_rule')")).scalar() is not None:
            tables.append("advisor_rule")
        conn.execute(text(f"truncate {', '.join(tables)} restart identity cascade"))
    try:
        yield sessionmaker(eng)
    finally:
        eng.dispose()


def drafted(rule: Rule) -> Rule:
    """The rule as the file holds it: unverified."""
    return rule.model_copy(update={"verified_by": None, "verified_at": None})


def body_of(rule: Rule, **changes: Any) -> RuleBody:
    raw = rule.model_dump(include={"title", "when", "lbs", "concept"}) | changes
    return RuleBody.model_validate(raw)


def add_catalogue(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        for concept in CATALOGUE:
            body = concept.body.model_dump(mode="json")
            session.add(
                Messkonzept(
                    document_hash=body["source"]["document"],
                    concept_key=f"{body['operator']}:{concept.concept_key}",
                    body=body,
                    body_hash=body_hash(body),
                    approved_by="user_fixture",
                    approved_at=AT,
                )
            )


def test_sync_adds_rows_unverified(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [drafted(R_PV), drafted(R_BEZUG)])
    with sessions() as session:
        rules = load_rules(session)

    assert [r.id for r in rules] == ["bezug", "pv-ueberschuss"]
    assert all(r.verified_by is None and r.verified_at is None for r in rules)
    assert rules[1].provenance == R_PV.provenance


def test_sync_refuses_a_row_with_a_verifier(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session, pytest.raises(ValueError):
        sync_rules(session, [R_PV])


def test_verify_sets_verifier_and_time_and_keeps_provenance(
    sessions: sessionmaker[Session],
) -> None:
    with sessions.begin() as session:
        sync_rules(session, [drafted(R_PV)])
    with sessions.begin() as session:
        verified = verify_rule(session, "pv-ueberschuss", body_of(R_PV), "user_admin_1", AT)

    assert verified.verified_by == "user_admin_1"
    assert verified.verified_at == AT
    assert verified.edited is False
    assert verified.provenance == R_PV.provenance
    with sessions() as session:
        assert load_rules(session) == [verified]


def test_edit_keeps_provenance_and_is_marked(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [drafted(R_PV)])
    changed = body_of(R_PV, title="PV surplus, corrected", lbs=["9992000000133"])
    with sessions.begin() as session:
        verified = verify_rule(session, "pv-ueberschuss", changed, "user_admin_1", AT)

    assert verified.edited is True
    assert verified.title == "PV surplus, corrected"
    assert verified.lbs == ["9992000000133"]
    assert verified.id == "pv-ueberschuss"
    assert verified.provenance == R_PV.provenance


def test_sync_never_overwrites_a_verified_row(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [drafted(R_PV)])
    with sessions.begin() as session:
        verify_rule(session, "pv-ueberschuss", body_of(R_PV, title="Mine"), "user_admin_1", AT)
    with sessions.begin() as session:
        sync_rules(session, [drafted(R_PV), drafted(R_BEZUG)])
    with sessions() as session:
        rules = {r.id: r for r in load_rules(session)}

    assert rules["pv-ueberschuss"].title == "Mine"
    assert rules["pv-ueberschuss"].verified_by == "user_admin_1"
    assert rules["bezug"].verified_by is None


def test_a_row_cannot_be_verified_without_a_verifier(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [drafted(R_PV)])
    for blank in ("", "   "):
        with sessions.begin() as session, pytest.raises(ValueError):
            verify_rule(session, "pv-ueberschuss", body_of(R_PV), blank, AT)
    with sessions() as session:
        assert load_rules(session)[0].verified_by is None


def test_verify_unknown_rule(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session, pytest.raises(UnknownRuleError):
        verify_rule(session, "no-such-rule", body_of(R_PV), "user_admin_1", AT)


def test_load_concepts_keeps_the_operators_records(sessions: sessionmaker[Session]) -> None:
    add_catalogue(sessions)
    with sessions() as session:
        ours = load_concepts(session, OPERATOR)
        theirs = load_concepts(session, OTHER_OPERATOR)

    assert sorted(c.body.number for c in ours) == ["1", "2", "3", "4", "5", "6", "7", "8"]
    assert [c.body.number for c in theirs] == ["1"]
    assert {c.body.operator for c in ours} == {OPERATOR}
    assert next(c for c in ours if c.body.number == "2").body == C2.body


def test_match_site_uses_only_the_verified_table(sessions: sessionmaker[Session]) -> None:
    add_catalogue(sessions)
    with sessions.begin() as session:
        sync_rules(session, [drafted(R_BEZUG)])
    with sessions() as session:
        before = match_site(session, facts(), OPERATOR)
    with sessions.begin() as session:
        verify_rule(session, "bezug", body_of(R_BEZUG), "user_admin_1", AT)
    with sessions() as session:
        after = match_site(session, facts(), OPERATOR)

    assert before.status == "none"
    assert after.status == "match"
    assert [c.number for c in after.candidates] == [C1.body.number]
