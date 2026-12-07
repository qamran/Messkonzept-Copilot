"""MKC-51 (feature 72): the recommendation quotes its legal reasons with their sources.

Pinned HTTP shape: `POST /api/advisor/recommend` (MKC-38) gains one field,
`legal_reasons: {"status": "found" | "not_covered" | "unavailable", "passages":
[QuotedPassage]}`, with `QuotedPassage` as in `test_why_api.py` (`chunk_id`, `source_id`,
`title`, `url`, `source_ref`, `quote` = the stored chunk text, `guard`).

- `found`: at least one relevant corpus passage, each quoted from the corpus with its
  document's title and URL (the source link).
- `not_covered`: retrieval ran and found nothing relevant (here: an empty corpus).
- `unavailable`: retrieval could not run (no embedder, or the query embedding failed). The
  recommendation itself still comes back unchanged (200): legal reasons never cost the user
  the recommendation, and "could not look" is never shown as "nothing found".
- The route builds no provider embedder of its own while `get_model_client` is replaced by a
  test (the `get_decision_client` rule of MKC-47), so lane B's recommendation tests can never
  reach an embedding provider.

What the legal-reasons query is (built from the facts or the shown concepts) is the
development agent's choice; the site here has a `§ 14a` heat pump, and the corpus holds the
`§ 14a` Absätze, so any sensible query finds one.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL

from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv
from tests.advisor.test_rules_api import user
from tests.rag.test_why_api import GUARDS, assert_quoted_from_corpus
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app

SITE = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2).model_dump(mode="json")
"""PV surplus and a heat pump under § 14a Modul 2 (scenario `pv-surplus-and-heat-pump-modul2`)."""


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    """MKC-572.1 (ruling C-16-13): the searches run under `FOUND_DEADLINE`, not the default
    6 s a busy machine's search may outlast; nothing hangs here, so it is setup, not a bound."""
    from tests.rag.test_legal_reasons_deadline import ENV, FOUND_DEADLINE

    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    yield from build_app(database_env, monkeypatch, dim)


def recommend(app: WhyApp) -> dict[str, Any]:
    response = app.client.post(RECOMMEND, json=SITE, headers=user())
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_the_recommendation_quotes_legal_reasons_with_source_links(app: WhyApp) -> None:
    rec = recommend(app)

    reasons = rec["legal_reasons"]
    assert reasons["status"] == "found"
    assert reasons["passages"], "found means at least one passage"
    assert_quoted_from_corpus(app, reasons["passages"])
    refs = {p["source_ref"] for p in reasons["passages"]}
    assert refs & {"§ 14a Abs. 1", "§ 14a Abs. 2"}, refs
    for passage in reasons["passages"]:
        assert passage["url"].startswith("https://")
        assert passage["title"]
    ids = [p["chunk_id"] for p in reasons["passages"]]
    assert len(ids) == len(set(ids))


def test_legal_reasons_never_show_an_unchecked_passage_as_clean(app: WhyApp) -> None:
    """The recommend route has no decision client here: no passage may claim "clean"."""
    app.decisions = None
    passages = recommend(app)["legal_reasons"]["passages"]
    assert passages
    assert {p["guard"] for p in passages} <= GUARDS - {"clean"}


def test_an_empty_corpus_gives_not_covered(app: WhyApp) -> None:
    with app.engine.begin() as conn:
        conn.execute(text("truncate chunk, corpus_document restart identity cascade"))

    rec = recommend(app)

    assert rec["legal_reasons"] == {"status": "not_covered", "passages": []}


def test_a_failed_query_embedding_keeps_the_recommendation(app: WhyApp) -> None:
    from mkc.models.types import TransientModelError
    from tests.rag.test_retriever import ScriptedEmbedder

    with_reasons = recommend(app)
    app.embedder = ScriptedEmbedder(app.dim, fail=TransientModelError("embed down"))

    rec = recommend(app)

    assert rec["legal_reasons"] == {"status": "unavailable", "passages": []}
    without = {k: v for k, v in rec.items() if k != "legal_reasons"}
    assert without == {k: v for k, v in with_reasons.items() if k != "legal_reasons"}


def test_no_embedder_gives_unavailable(app: WhyApp) -> None:
    app.embedder = None

    rec = recommend(app)

    assert rec["legal_reasons"] == {"status": "unavailable", "passages": []}
    assert rec["concepts"], "the recommendation itself is there"


def test_no_provider_embedder_while_the_model_client_is_a_test_fake(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only `get_model_client` is replaced (as in lane B's tests): the embedder dependency
    must not build a provider embedder, and the recommendation still comes back."""
    from mkc.api.why import get_query_embedder
    from mkc.models.client import EmbeddingClient
    from mkc.rag.embeddings import ProviderEmbedder

    built: list[str] = []

    def no_build(*_args: Any, **_kwargs: Any) -> Any:
        built.append("built")
        raise AssertionError("a provider embedder was built under a test's fake model client")

    monkeypatch.setattr(ProviderEmbedder, "from_settings", no_build)
    monkeypatch.setattr(EmbeddingClient, "from_settings", no_build)
    del app.app.dependency_overrides[get_query_embedder]

    rec = recommend(app)

    assert built == []
    assert rec["legal_reasons"] == {"status": "unavailable", "passages": []}


def test_the_embedder_is_built_with_from_settings(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """N7: with no test fake in place, the routes build their embedder through
    `ProviderEmbedder.from_settings` (the provider errors are then classified)."""
    from mkc.advisor.api import get_model_client
    from mkc.api.why import get_query_embedder
    from mkc.models.client import EmbeddingClient
    from tests.rag.test_retriever import ScriptedEmbedder

    def no_provider(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("build the embedder with ProviderEmbedder.from_settings")

    embedder = ScriptedEmbedder(app.dim)
    monkeypatch.setattr(
        "mkc.rag.embeddings.ProviderEmbedder.from_settings", lambda *_a, **_k: embedder
    )
    monkeypatch.setattr(EmbeddingClient, "from_settings", no_provider)
    del app.app.dependency_overrides[get_query_embedder]
    del app.app.dependency_overrides[get_model_client]

    rec = recommend(app)

    assert embedder.queries, "the from_settings embedder embedded the legal-reasons query"
    assert rec["legal_reasons"]["status"] == "found"


@pytest.mark.parametrize(
    "test",
    [
        test_the_recommendation_quotes_legal_reasons_with_source_links,
        test_legal_reasons_never_show_an_unchecked_passage_as_clean,
        test_an_empty_corpus_gives_not_covered,
        test_the_embedder_is_built_with_from_settings,
    ],
    ids=lambda test: test.__name__.removeprefix("test_").removeprefix("_"),
)
def test_the_found_tests_hold_on_a_busy_machine(
    test: Any, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-572.1 (ruling C-16-13): a test here that expects `found` through the route checks
    the search, not the machine's speed: every search it makes has a deadline above
    `BUSY_SEARCH`, what a busy machine's search may take. Red under the default 6 s deadline.
    The test runs at full speed; it only records the deadlines (`record_deadlines`)."""
    from tests.busy_machine import run_as_test
    from tests.rag.test_legal_reasons_deadline import BUSY_SEARCH, record_deadlines

    with monkeypatch.context() as busy:
        deadlines = record_deadlines(busy)
        run_as_test(test, request)
    assert deadlines, "the test searched"
    assert min(deadlines) > BUSY_SEARCH, f"deadlines {deadlines}: a busy machine outlasts them"
