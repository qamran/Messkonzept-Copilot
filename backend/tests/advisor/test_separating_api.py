"""MKC-317: the advisor routes carry the separating facts.

`POST /api/advisor/questions` takes the new PV facts in its `SiteFacts` body and asks the
nested questions (`test_separating_facts.py`); `POST /api/advisor/facts` returns them as the
model extracted them.

MKC-317.2 (coordinator ruling 2, feature 52, decision 121): the two questions are asked only
when they change the result, that is when a remaining concept of the operator depends on
the answer. The route reads the stored rule table and catalogue for that, so the question
tests run over the test database with the separating fixtures (3.3, 4.2, 5.2 and their
twins); an operator whose concepts never use the facts is not asked them.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from mkc.advisor.rules import sync_rules
from mkc.api.app import create_app
from mkc.config import Settings
from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.advisor.conditional_fixtures import BERLIN_HASH
from tests.advisor.fakes import household
from tests.advisor.separating_fixtures import BERLIN, SEPARATING_CATALOGUE, SEPARATING_RULES
from tests.advisor.test_api import Setup
from tests.advisor.test_rules_api import ISSUER, KEY, ORIGIN, user

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
QUESTIONS = "/api/advisor/questions"
AT = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _yes_case(operator_id: str = BERLIN, **pv: Any) -> dict[str, Any]:
    return {
        "operator_id": operator_id,
        "pv": {"kwp": None, "feed_in": "surplus", "generation_metered": True} | pv,
        "battery": {"present": True, "inverter": "separate"},
        "sve": [],
        "extra_households": 0,
        "unknown": ["pv.kwp"],
        "out_of_scope": [],
    }


@pytest.fixture
def api(database_env: URL) -> Iterator[TestClient]:
    """The app over the test database: the separating catalogue and its rows as a sync
    stores them (2.2's human-verified prose row is left out: a sync never stores one, and
    it plays no part in the 'yes' case)."""
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        conn.execute(text("truncate messkonzept, advisor_rule restart identity cascade"))
    with sessionmaker(eng).begin() as session:
        for concept in SEPARATING_CATALOGUE:
            body = concept.body.model_dump(mode="json")
            session.add(
                Messkonzept(
                    document_hash=BERLIN_HASH,
                    concept_key=concept.concept_key,
                    body=body,
                    body_hash=body_hash(body),
                    approved_by="user_fixture",
                    approved_at=AT,
                )
            )
        sync_rules(session, [r for r in SEPARATING_RULES if r.status != "human_verified"])
    eng.dispose()
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    app = create_app(settings, key_resolver=lambda _t: KEY.public_key())
    yield TestClient(app)


def test_the_questions_route_asks_for_several_plants(api: TestClient) -> None:
    response = api.post(QUESTIONS, json=_yes_case(), headers=user())

    assert response.status_code == 200
    assert [(q["field"], q["options"]) for q in response.json()] == [
        ("pv.several_plants", ["yes", "no"])
    ]


def test_the_questions_route_asks_for_the_delimitation(api: TestClient) -> None:
    response = api.post(QUESTIONS, json=_yes_case(several_plants=True), headers=user())

    assert response.status_code == 200
    assert [q["field"] for q in response.json()] == ["pv.delimitation"]


def test_the_questions_route_asks_nothing_once_answered(api: TestClient) -> None:
    body = _yes_case(several_plants=True, delimitation=False)

    response = api.post(QUESTIONS, json=body, headers=user())

    assert response.status_code == 200
    assert response.json() == []


def test_an_operator_without_such_concepts_is_not_asked(api: TestClient) -> None:
    # Coordinator ruling 2 (feature 52): the operator has no concept that depends on the
    # plant count, so the answer changes nothing and the question is not asked.
    response = api.post(QUESTIONS, json=_yes_case("andere-netz"), headers=user())

    assert response.status_code == 200
    assert response.json() == []


def test_the_facts_route_returns_the_new_facts(setup: Setup, token: str) -> None:
    parsed = household()
    parsed["pv"] = parsed["pv"] | {"generation_metered": True, "several_plants": True}
    api, _model = setup(parsed)

    response = api.post(
        "/api/advisor/facts", json={"text": "EFH mit zwei PV-Anlagen", "operator_id": "x"},
        headers=_auth(token),
    )  # fmt: skip

    assert response.status_code == 200
    pv = response.json()["pv"]
    assert (pv["several_plants"], pv["delimitation"]) == (True, None)
