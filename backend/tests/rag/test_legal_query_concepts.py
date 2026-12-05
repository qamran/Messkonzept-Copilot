"""MKC-394 item 2, answer 10: a recommendation with more than one concept.

Pinned (coordinator answer 10): the query names every recommended concept's title and meter
purposes, deduplicated, in the recommendation's order, cut to the length bound: titles
first, then purposes, then facts. `legal_query` takes one `Concept` or a sequence of them;
the recommend route hands over every concept of `Recommendation.concepts` (as record keys,
loaded inside the search).
"""

from collections.abc import Iterator

import pytest
from sqlalchemy.engine import URL

from mkc.advisor.facts import SiteFacts
from mkc.advisor.match import Concept
from tests.advisor.scenarios import C2, C3, C4, C8, VERBRAUCH, Z1_BEZUG, concept, facts, meter, pv
from tests.advisor.test_rules_api import user
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app

SITE = facts(pv=pv(), battery={"present": True, "inverter": "shared"})
PLAIN = SiteFacts(operator_id="x")


def abgrenzung(title: str, meters: int) -> Concept:
    """A record with `meters` Abgrenzung meters behind Z1."""
    sub = [meter(f"Z{n + 3}", "Abgrenzung", ["Bezug"], upstream="Z1") for n in range(meters)]
    return concept(303, "11", title, [Z1_BEZUG, *sub], [], [(VERBRAUCH, "stated")])


def test_every_title_in_the_recommendations_order_then_the_facts() -> None:
    from mkc.rag.answer import legal_query

    query = legal_query(SITE, concept=[C3, C4])

    assert C3.body.title in query and C4.body.title in query, query
    assert query.index(C3.body.title) < query.index(C4.body.title), query
    assert query.index(C4.body.title) < query.index("Stromspeicher"), "facts after titles"


def test_one_concept_or_a_list_of_one_give_the_same_query() -> None:
    from mkc.rag.answer import legal_query

    assert legal_query(SITE, concept=[C4]) == legal_query(SITE, concept=C4)


def test_titles_and_purposes_are_deduplicated() -> None:
    from mkc.rag.answer import legal_query

    assert legal_query(SITE, concept=[C3, C3]) == legal_query(SITE, concept=C3)
    two = legal_query(PLAIN, concept=abgrenzung("Gewerbe", 2))
    assert two.count("Abgrenzung") == legal_query(PLAIN, concept=abgrenzung("Gewerbe", 1)).count(
        "Abgrenzung"
    ), two


def test_titles_come_first_when_the_bound_cuts() -> None:
    from mkc.rag.answer import MAX_QUESTION_CHARS, legal_query

    long_title = "Speicher Erzeugung " * 48  # 912 characters
    query = legal_query(SITE, concept=[abgrenzung(long_title, 1), C4])

    assert len(query) <= MAX_QUESTION_CHARS, len(query)
    assert C4.body.title in query, "the second title comes before any purpose or fact"
    assert "Stromspeicher" not in query, "the facts are cut first"


# --- the route: an ambiguous recommendation names both concepts -----------------------------


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def test_the_route_names_every_recommended_concept(app: WhyApp) -> None:
    response = app.client.post(
        RECOMMEND, json=facts(pv=pv()).model_dump(mode="json"), headers=user()
    )
    assert response.status_code == 200, response.text
    assert [c["number"] for c in response.json()["concepts"]] == ["2", "8"]

    query = app.embedder.queries[-1]
    assert C8.body.title in query, query
    assert query.index(C2.body.title) < query.index(C8.body.title), query
