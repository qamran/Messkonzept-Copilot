"""MKC-51 mutation pass: the legal reasons never cost the user the recommendation.

The recommend route now embeds a query and asks the injection guard in production. Each
failure kind of that search must leave `POST /api/advisor/recommend` at 200 with the rest of
the recommendation unchanged, and no provider message in the response or the log:

- the search cannot run (an embedding error of any class, a timeout, a missing corpus table,
  a database error while quoting, an embedder or decision client that cannot be built):
  `legal_reasons == {"status": "unavailable", "passages": []}`;
- the guard fails (a decision-client error or a timeout): the passages are still shown, each
  `not_checked` (decision 129, MKC-47 review N3), never `clean`.

`test_legal_reasons_api.py` pins no embedder and an embedding `ModelError`;
`test_legal_reasons_more.py` a database error inside `retrieve`.
"""

import logging
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.test_rules_api import user
from tests.rag.test_legal_reasons_api import SITE
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app

SECRET = "Musterstraße 7 Geheim"
"""A provider message that quotes user input: never in the response or the log."""

UNAVAILABLE = {"status": "unavailable", "passages": []}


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


def post(app: WhyApp) -> Any:
    return app.client.post(RECOMMEND, json=SITE, headers=user())


def without_reasons(rec: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in rec.items() if k != "legal_reasons"}


def assert_kept(app: WhyApp, response: Any, before: dict[str, Any]) -> dict[str, Any]:
    """200, the recommendation unchanged, no provider message in the response."""
    assert response.status_code == 200, response.text
    assert SECRET not in response.text
    rec: dict[str, Any] = response.json()
    assert without_reasons(rec) == without_reasons(before)
    assert rec["concepts"], "the recommendation itself is there"
    return rec


def assert_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    for record in caplog.records:
        assert SECRET not in record.getMessage()


def _errors() -> list[Exception]:
    from mkc.models.types import ModelConfigError, TransientModelError

    return [
        TransientModelError(f"embed down: {SECRET}"),
        ModelConfigError(f"bad key: {SECRET}"),
        TimeoutError(f"timed out: {SECRET}"),
        RuntimeError(f"unexpected: {SECRET}"),
    ]


@pytest.mark.parametrize("error", _errors(), ids=lambda e: type(e).__name__)
def test_any_embedding_error_or_timeout_is_unavailable(
    app: WhyApp, error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    from tests.rag.test_retriever import ScriptedEmbedder

    before = post(app).json()
    app.embedder = ScriptedEmbedder(app.dim, fail=error)

    with caplog.at_level(logging.DEBUG):
        rec = assert_kept(app, post(app), before)

    assert rec["legal_reasons"] == UNAVAILABLE
    assert_not_logged(caplog)
    assert any(type(error).__name__ in r.getMessage() for r in caplog.records), (
        "the failure is logged by its class"
    )


@pytest.mark.parametrize(
    "error",
    [TimeoutError(f"guard timed out: {SECRET}"), RuntimeError(f"guard broke: {SECRET}")],
    ids=lambda e: type(e).__name__,
)
def test_a_guard_error_shows_the_passages_not_checked(
    app: WhyApp, error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    from mkc.decision.client import DecisionClient
    from tests.decision.fakes import ScriptedDecisionModel

    before = post(app).json()

    def fail(*_args: Any) -> Any:
        raise error

    app.decisions = DecisionClient(ScriptedDecisionModel(answer=fail))

    with caplog.at_level(logging.DEBUG):
        rec = assert_kept(app, post(app), before)

    reasons = rec["legal_reasons"]
    assert reasons["status"] == "found"
    assert reasons["passages"]
    assert {p["guard"] for p in reasons["passages"]} == {"not_checked"}
    assert_not_logged(caplog)


def test_a_decision_provider_outage_shows_the_passages_not_checked(app: WhyApp) -> None:
    from tests.rag.why_fixtures import failing_decisions

    before = post(app).json()
    app.decisions = failing_decisions()

    rec = assert_kept(app, post(app), before)

    reasons = rec["legal_reasons"]
    assert reasons["status"] == "found"
    assert {p["guard"] for p in reasons["passages"]} == {"not_checked"}
    assert "decision provider down" not in str(rec)


def test_a_missing_corpus_table_is_unavailable(app: WhyApp) -> None:
    """The corpus was never migrated or loaded here: the search fails, the advice stays."""
    before = post(app).json()
    with app.engine.begin() as conn:
        conn.execute(text("alter table chunk rename to chunk_mkc51_away"))
    try:
        rec = assert_kept(app, post(app), before)
    finally:
        with app.engine.begin() as conn:
            conn.execute(text("alter table chunk_mkc51_away rename to chunk"))

    assert rec["legal_reasons"] == UNAVAILABLE


def test_a_database_error_while_quoting_is_unavailable(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second database step (the passages' documents) fails after the search found
    passages: `unavailable`, and the request's transaction still commits (a savepoint)."""
    before = post(app).json()

    def broken(session: Session, *_args: Any) -> Any:
        session.execute(text("select 1 / 0"))  # aborts the transaction

    monkeypatch.setattr("mkc.rag.answer._quote", broken)

    rec = assert_kept(app, post(app), before)

    assert rec["legal_reasons"] == UNAVAILABLE


def _real_dependencies(app: WhyApp) -> None:
    """The production dependencies, not the test overrides."""
    from mkc.advisor.api import get_decision_client, get_model_client
    from mkc.api.why import get_query_embedder

    for dependency in (get_query_embedder, get_model_client, get_decision_client):
        del app.app.dependency_overrides[dependency]


def test_an_embedder_that_cannot_be_built_is_unavailable(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """No embedding key in production: the real `get_query_embedder` gives None."""
    from mkc.models.types import ModelConfigError

    before = post(app).json()

    def no_key(*_args: Any, **_kwargs: Any) -> Any:
        raise ModelConfigError(f"no key: {SECRET}")

    monkeypatch.setattr("mkc.rag.embeddings.ProviderEmbedder.from_settings", no_key)
    monkeypatch.setattr("mkc.decision.client.DecisionClient.from_settings", no_key)
    _real_dependencies(app)

    with caplog.at_level(logging.DEBUG):
        rec = assert_kept(app, post(app), before)

    assert rec["legal_reasons"] == UNAVAILABLE
    assert_not_logged(caplog)


def test_a_decision_client_that_cannot_be_built_leaves_the_passages_not_checked(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.models.types import ModelConfigError
    from tests.rag.test_retriever import ScriptedEmbedder

    before = post(app).json()

    def no_key(*_args: Any, **_kwargs: Any) -> Any:
        raise ModelConfigError(f"no key: {SECRET}")

    embedder = ScriptedEmbedder(app.dim)
    monkeypatch.setattr(
        "mkc.rag.embeddings.ProviderEmbedder.from_settings", lambda *_a, **_k: embedder
    )
    monkeypatch.setattr("mkc.decision.client.DecisionClient.from_settings", no_key)
    _real_dependencies(app)

    rec = assert_kept(app, post(app), before)

    reasons = rec["legal_reasons"]
    assert reasons["status"] == "found"
    assert {p["guard"] for p in reasons["passages"]} == {"not_checked"}


def _a_guard_timeout_shows_the_passages_not_checked(
    app: WhyApp, caplog: pytest.LogCaptureFixture
) -> None:
    """One case of the parametrized guard-error test, with its fixtures only."""
    test_a_guard_error_shows_the_passages_not_checked(
        app, TimeoutError(f"guard timed out: {SECRET}"), caplog
    )


@pytest.mark.parametrize(
    "test",
    [
        _a_guard_timeout_shows_the_passages_not_checked,
        test_a_decision_provider_outage_shows_the_passages_not_checked,
        test_a_decision_client_that_cannot_be_built_leaves_the_passages_not_checked,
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
