"""MKC-51.3: the legal-reasons query and a database error in the search.

- `legal_query(facts)` builds the search from the site facts: `§ 14a` with the module for a
  controllable consumer under a module, words for PV and a battery, each part once.
- A database error in the search (the transaction aborted) gives `unavailable` and keeps the
  recommendation: the search runs in a savepoint.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv
from tests.advisor.test_rules_api import user
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app


def test_the_query_names_the_module_of_a_controllable_consumer() -> None:
    from mkc.rag.answer import legal_query

    query = legal_query(facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2))

    assert "§ 14a" in query
    assert "Wärmepumpe" in query
    assert "Modul 2" in query
    assert "Photovoltaik" in query
    assert "Stromspeicher" not in query


def test_the_query_without_a_module_or_pv() -> None:
    from mkc.advisor.facts import Battery, SiteFacts, Sve
    from mkc.rag.answer import legal_query

    site = SiteFacts(
        operator_id="x",
        sve=[Sve(type="wallbox"), Sve(type="wallbox")],
        battery=Battery(present=True),
    )
    query = legal_query(site)

    assert "§ 14a" not in query
    assert query.count("Wallbox") == 1, "each part once"
    assert "Stromspeicher" in query
    assert "Photovoltaik" not in query
    assert query.startswith("Messstellenbetrieb Messkonzept")


def test_an_absent_battery_adds_nothing() -> None:
    from mkc.advisor.facts import Battery, SiteFacts
    from mkc.rag.answer import legal_query

    query = legal_query(SiteFacts(operator_id="x", battery=Battery(present=False)))

    assert query == "Messstellenbetrieb Messkonzept"


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def test_a_database_error_in_the_search_keeps_the_recommendation(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2).model_dump(mode="json")
    before = app.client.post(RECOMMEND, json=site, headers=user()).json()

    def broken(_query: str, _k: int, *, session: Session, **_kwargs: Any) -> Any:
        session.execute(text("select 1 / 0"))  # aborts the transaction

    monkeypatch.setattr("mkc.rag.answer.retrieve", broken)

    response = app.client.post(RECOMMEND, json=site, headers=user())

    assert response.status_code == 200, response.text
    rec = response.json()
    assert rec["legal_reasons"] == {"status": "unavailable", "passages": []}
    assert {k: v for k, v in rec.items() if k != "legal_reasons"} == {
        k: v for k, v in before.items() if k != "legal_reasons"
    }


def test_the_session_stays_usable_after_a_database_error(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The search runs in a savepoint: the caller's transaction can go on afterwards."""
    from mkc.rag.answer import find_legal_reasons
    from tests.rag.test_retriever import ScriptedEmbedder

    def broken(_query: str, _k: int, *, session: Session, **_kwargs: Any) -> Any:
        session.execute(text("select 1 / 0"))

    monkeypatch.setattr("mkc.rag.answer.retrieve", broken)
    site = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2)
    with Session(app.engine) as session, session.begin():
        reasons = find_legal_reasons(
            session, site, embedder=ScriptedEmbedder(app.dim), decisions=None
        )
        assert reasons.status == "unavailable"
        assert session.execute(text("select 1")).scalar() == 1
