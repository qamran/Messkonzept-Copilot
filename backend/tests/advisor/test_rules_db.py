"""MKC-37: the rule table in the database, and matching against the catalogue.

New ruling 1 (01.12.2026): derived and machine-verified rows need no human; the user
reviews only `needs_review` rows in the product; `match` never uses a `needs_review` row.

Pinned:

- table `advisor_rule` (a new migration; the next free number from `main`);
- `mkc.advisor.rules.sync_rules(session, rules)`: adds new rows and replaces the stored
  version of rows that are not `human_verified`; never overwrites a `human_verified` row;
  refuses (`ValueError`) an incoming `human_verified` row or one with a verifier;
- `mkc.advisor.rules.load_rules(session) -> list[Rule]`, ordered by id;
- `mkc.advisor.rules.verify_rule(session, rule_id, body: RuleBody, verified_by: str,
  at: datetime) -> Rule`: only for a `needs_review` row (else `NotReviewableError(ValueError)`);
  stores the body, sets status `human_verified`, `verified_by` and `verified_at`, keeps `id`
  and `provenance` (drafter, checker, citation, sources); `edited` is true when the body
  differs from the drafted one; a blank verifier is a `ValueError`; an unknown id is
  `UnknownRuleError(LookupError)`;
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
    NotReviewableError,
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
    rule,
)

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
AT = datetime(2026, 12, 1, 11, 30, tzinfo=UTC)
ADMIN = "user_admin_1"

PENDING = rule(
    "bezug",
    {"pv": False, "sve": False},
    R_BEZUG.lbs,
    R_BEZUG.concept.model_dump(),
    status="needs_review",
)
"""The household rule as the models left it: they disagreed."""
MACHINE = rule("pv-ueberschuss", R_PV.when.model_dump(), R_PV.lbs, status="machine_verified")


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
                    concept_key=concept.concept_key,
                    body=body,
                    body_hash=body_hash(body),
                    approved_by="user_fixture",
                    approved_at=AT,
                )
            )


def test_sync_stores_rows_with_status_and_provenance(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [R_PV, PENDING, MACHINE.model_copy(update={"id": "pv-maschine"})])
    with sessions() as session:
        rules = load_rules(session)

    assert [(r.id, r.status) for r in rules] == [
        ("bezug", "needs_review"),
        ("pv-maschine", "machine_verified"),
        ("pv-ueberschuss", "derived"),
    ]
    assert rules[0].provenance == PENDING.provenance
    assert rules[2].provenance == R_PV.provenance


def test_sync_refuses_a_human_verified_row(sessions: sessionmaker[Session]) -> None:
    human = rule("bezug", {"pv": False}, R_BEZUG.lbs, status="human_verified")
    with sessions.begin() as session, pytest.raises(ValueError):
        sync_rules(session, [human])


def test_sync_replaces_rows_that_are_not_human_verified(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [R_PV])
    with sessions.begin() as session:
        sync_rules(session, [R_PV.model_copy(update={"title": "Re-derived"})])
    with sessions() as session:
        assert load_rules(session)[0].title == "Re-derived"


def test_verify_a_needs_review_row(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [PENDING])
    with sessions.begin() as session:
        verified = verify_rule(session, "bezug", body_of(PENDING), ADMIN, AT)

    assert verified.status == "human_verified"
    assert verified.verified_by == ADMIN
    assert verified.verified_at == AT
    assert verified.edited is False
    assert verified.provenance == PENDING.provenance
    with sessions() as session:
        assert load_rules(session) == [verified]


def test_edit_keeps_provenance_and_is_marked(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [PENDING])
    changed = body_of(PENDING, title="Household, corrected", when={"pv": False})
    with sessions.begin() as session:
        verified = verify_rule(session, "bezug", changed, ADMIN, AT)

    assert verified.edited is True
    assert verified.title == "Household, corrected"
    assert verified.when.sve is None
    assert verified.id == "bezug"
    assert verified.provenance == PENDING.provenance


@pytest.mark.parametrize("status", ["derived", "machine_verified"])
def test_only_needs_review_rows_are_reviewed(sessions: sessionmaker[Session], status: str) -> None:
    row = rule("pv-ueberschuss", R_PV.when.model_dump(), R_PV.lbs, status=status)
    with sessions.begin() as session:
        sync_rules(session, [row])
    with sessions.begin() as session, pytest.raises(NotReviewableError):
        verify_rule(session, "pv-ueberschuss", body_of(row), ADMIN, AT)
    with sessions() as session:
        assert load_rules(session)[0].status == status


def test_sync_never_overwrites_a_human_verified_row(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        sync_rules(session, [PENDING])
    with sessions.begin() as session:
        verify_rule(session, "bezug", body_of(PENDING, title="Mine"), ADMIN, AT)
    with sessions.begin() as session:
        sync_rules(session, [PENDING, R_PV])
    with sessions() as session:
        rules = {r.id: r for r in load_rules(session)}

    assert rules["bezug"].title == "Mine"
    assert rules["bezug"].status == "human_verified"
    assert rules["pv-ueberschuss"].status == "derived"


def test_a_row_cannot_become_human_verified_without_a_verifier(
    sessions: sessionmaker[Session],
) -> None:
    with sessions.begin() as session:
        sync_rules(session, [PENDING])
    for blank in ("", "   "):
        with sessions.begin() as session, pytest.raises(ValueError):
            verify_rule(session, "bezug", body_of(PENDING), blank, AT)
    with sessions() as session:
        stored = load_rules(session)[0]
    assert stored.status == "needs_review"
    assert stored.verified_by is None


def test_verify_unknown_rule(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session, pytest.raises(UnknownRuleError):
        verify_rule(session, "no-such-rule", body_of(PENDING), ADMIN, AT)


def test_load_concepts_keeps_the_operators_records(sessions: sessionmaker[Session]) -> None:
    add_catalogue(sessions)
    with sessions() as session:
        ours = load_concepts(session, OPERATOR)
        theirs = load_concepts(session, OTHER_OPERATOR)

    assert sorted(c.body.number for c in ours) == ["1", "2", "3", "4", "5", "6", "7", "8"]
    assert [c.body.number for c in theirs] == ["1"]
    assert {c.body.operator for c in ours} == {OPERATOR}
    assert next(c for c in ours if c.body.number == "2").body == C2.body
    assert {c.document_hash for c in ours} == {C2.body.source.document}


def test_match_site_never_uses_needs_review_rows(sessions: sessionmaker[Session]) -> None:
    add_catalogue(sessions)
    with sessions.begin() as session:
        sync_rules(session, [PENDING])
    with sessions() as session:
        before = match_site(session, facts(), OPERATOR)
    with sessions.begin() as session:
        verify_rule(session, "bezug", body_of(PENDING), ADMIN, AT)
    with sessions() as session:
        after = match_site(session, facts(), OPERATOR)

    assert before.status == "none"
    assert after.status == "match"
    assert [c.number for c in after.candidates] == [C1.body.number]
    assert after.candidates[0].rules[0].status == "human_verified"


def test_match_site_uses_derived_rows(
    sessions: sessionmaker[Session],
) -> None:
    add_catalogue(sessions)
    with sessions.begin() as session:
        sync_rules(session, [R_BEZUG])
    with sessions() as session:
        result = match_site(session, facts(), OPERATOR)

    assert result.status == "match"
    assert result.candidates[0].rules[0].status == "derived"
