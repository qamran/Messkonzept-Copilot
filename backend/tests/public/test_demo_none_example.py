"""MKC-438 item 6 (coordinator ruling 7): one demo site that no rule fits.

Production's five examples were 3 `match`, 1 `ambiguous` and 1 `conditional` (03.12.2026).
`DEFAULT_SITES` gains one synthetic Stromnetz Berlin site whose facts no rule fits, so the
demo also shows a `none` result. Pinned: the five MKC-43 sites stay, in their order, and
exactly one site is added; against the test catalogue below that site's recommendation is
`none`, with no concept, no conditional concept and no scope note (the rules give the
`none`, not an out-of-scope fact). Its id and facts are the development agent's choice.

The test catalogue: the advisor's synthetic scenario records and rules
(`tests.advisor.scenarios`), relabelled to `stromnetz-berlin` so the default sites reach them.
The human-verified heat pump rule is stored as `machine_verified` (a sync never stores a
human-verified row; both statuses are usable). No live call, no production rule sync.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.rules import Rule, sync_rules
from mkc.api import public
from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.advisor.scenarios import CATALOGUE, OPERATOR, RULES
from tests.public.stage import PUBLIC_EXAMPLES, app_client

BERLIN = "stromnetz-berlin"
MKC_43_SITES = [
    "berlin-pv-surplus",
    "berlin-pv-battery",
    "berlin-pv-full-feed-in",
    "berlin-heat-pump",
    "berlin-pv-meter-open",
]
AT = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def syncable(rule: Rule) -> Rule:
    if rule.status != "human_verified":
        return rule
    row = rule.model_dump() | {"status": "machine_verified", "verified_by": None}
    return Rule.model_validate(row | {"verified_at": None})


@pytest.fixture
def berlin_catalogue(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    with engine.begin() as conn:
        conn.execute(text("truncate advisor_rule restart identity cascade"))
    with sessions.begin() as session:
        for concept in CATALOGUE:
            if concept.body.operator != OPERATOR:
                continue
            body = concept.body.model_dump(mode="json") | {"operator": BERLIN}
            session.add(
                Messkonzept(
                    document_hash="e" * 64,
                    concept_key=f"{BERLIN}:{concept.body.number}",
                    body=body,
                    body_hash=body_hash(body),
                    approved_by="user_fixture",
                    approved_at=AT,
                )
            )
        sync_rules(session, [syncable(rule) for rule in RULES])
    monkeypatch.delenv("MKC_DEMO_EXAMPLES_FILE", raising=False)
    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", "1000")


def served() -> dict[str, dict[str, Any]]:
    response = app_client().get(PUBLIC_EXAMPLES)
    assert response.status_code == 200, response.text
    return {example["id"]: example for example in response.json()["examples"]}


def test_one_site_is_added_after_the_mkc_43_sites() -> None:
    ids = [site.id for site in public.DEFAULT_SITES]

    assert ids[: len(MKC_43_SITES)] == MKC_43_SITES
    assert len(ids) == len(MKC_43_SITES) + 1


@pytest.mark.usefixtures("berlin_catalogue")
def test_the_added_site_ends_none_because_no_rule_fits() -> None:
    examples = served()
    added = [e for e in examples.values() if e["id"] not in MKC_43_SITES]

    assert len(added) == 1, sorted(examples)
    recommendation = added[0]["recommendation"]
    assert recommendation["status"] == "none"
    assert recommendation["concepts"] == []
    assert recommendation["conditional"] == []
    assert added[0]["facts"]["out_of_scope"] == []
    assert added[0]["facts"]["operator_id"] == BERLIN


@pytest.mark.usefixtures("berlin_catalogue")
def test_the_mkc_43_sites_do_not_end_none_on_the_test_catalogue() -> None:
    """Guard: the test catalogue is one some rules fit, so a `none` there means something."""
    examples = served()

    statuses = {site: examples[site]["recommendation"]["status"] for site in MKC_43_SITES}
    assert "none" not in statuses.values(), statuses
