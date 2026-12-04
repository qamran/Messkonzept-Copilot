"""MKC-394 item 2: the legal-reasons query uses the recommended concept and the site facts.

Pinned (coordinator ruling 2):

- `mkc.rag.answer.legal_query(facts, concept=None)`: `concept` is the recommended record
  (`mkc.advisor.match.Concept`), keyword, optional. Without it the query is today's (the
  MKC-51 tests still call `legal_query(facts)`). With it the query names the concept's title
  (verbatim) and words for its meters' purposes (an `Abgrenzung` meter puts "Abgrenzung" in
  the query), and still the facts; it is never longer than `MAX_QUESTION_CHARS`.
- The recommend route hands the recommended concept to the search (how is the development
  agent's choice). Seen here through the scripted embedder's `queries`: two sites whose facts
  give the same query today, but which get different concepts (`3` and `7`), get different
  queries, each naming its own concept's title.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy.engine import URL

from mkc.advisor.facts import Battery, SiteFacts
from tests.advisor.scenarios import (
    C3,
    C4,
    C7,
    VERBRAUCH,
    Z1_BEZUG,
    concept,
    facts,
    meter,
    pv,
)
from tests.advisor.test_rules_api import user
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app

PV_SITE = facts(pv=pv())
ABGRENZUNG = concept(
    301,
    "9",
    "Gewerbe mit Untermessung",
    [Z1_BEZUG, meter("Z3", "Abgrenzung", ["Bezug"], upstream="Z1")],
    [],
    [(VERBRAUCH, "stated")],
)


def test_the_query_names_the_concepts_title() -> None:
    from mkc.rag.answer import legal_query

    for record in (C3, C4, C7):
        assert record.body.title in legal_query(PV_SITE, concept=record)


def test_two_concepts_for_the_same_facts_get_different_queries() -> None:
    from mkc.rag.answer import legal_query

    assert legal_query(PV_SITE, concept=C3) != legal_query(PV_SITE, concept=C7)


def test_the_query_names_the_meters_purposes() -> None:
    from mkc.rag.answer import legal_query

    plain = SiteFacts(operator_id="x")

    assert "Abgrenzung" in legal_query(plain, concept=ABGRENZUNG)
    assert "Abgrenzung" not in legal_query(plain, concept=C3)


def test_the_query_still_uses_the_facts() -> None:
    from mkc.rag.answer import legal_query

    with_battery = SiteFacts(operator_id="x", battery=Battery(present=True))
    without = SiteFacts(operator_id="x")

    assert "Stromspeicher" in legal_query(with_battery, concept=C4)
    assert legal_query(with_battery, concept=C4) != legal_query(without, concept=C4)


def test_the_query_is_bounded() -> None:
    from mkc.rag.answer import MAX_QUESTION_CHARS, legal_query

    huge = concept(
        302,
        "10",
        "Speicher Abgrenzung Erzeugung " * 200,
        [Z1_BEZUG, meter("Z3", "Abgrenzung", ["Bezug"], upstream="Z1")],
        [],
        [(VERBRAUCH, "stated")],
    )
    site = facts(
        pv=pv(),
        battery={"present": True, "inverter": "shared"},
        sve=[{"type": "heat_pump", "modul14a": 2}, {"type": "wallbox", "modul14a": 1}],
    )

    query = legal_query(site, concept=huge)

    assert query.strip()
    assert len(query) <= MAX_QUESTION_CHARS, len(query)


def test_without_a_concept_the_query_is_unchanged() -> None:
    """Guard: the MKC-51 query for a site without a recommended concept stays as it was."""
    from mkc.rag.answer import legal_query

    assert legal_query(SiteFacts(operator_id="x")) == "Messstellenbetrieb Messkonzept"


# --- the route hands the recommended concept to the search ----------------------------------

GENERATION_METERED = facts(pv=pv(generation_metered=True))
"""Scenario `pv-generation-metered`: concept 3."""
FULL_FEED_IN = facts(pv=pv(feed_in="full", generation_metered=None))
"""Scenario `pv-full-feed-in`: concept 7."""


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def searched_query(app: WhyApp, site: SiteFacts, number: str) -> str:
    response = app.client.post(RECOMMEND, json=site.model_dump(mode="json"), headers=user())
    assert response.status_code == 200, response.text
    assert [c["number"] for c in response.json()["concepts"]] == [number]
    query: str = app.embedder.queries[-1]
    return query


def test_the_route_searches_with_the_recommended_concept(app: WhyApp) -> None:
    metered = searched_query(app, GENERATION_METERED, "3")
    full = searched_query(app, FULL_FEED_IN, "7")

    assert metered != full, "two concepts, two queries"
    assert C3.body.title in metered
    assert C7.body.title in full
