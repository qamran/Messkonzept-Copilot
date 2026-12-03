"""MKC-367 (PR #358 review note 3): "ask why" answers a clean 503 whenever it cannot run.

Pinned: `POST /api/advisor/why` answers 503 with the existing detail `mkc.api.why.UNAVAILABLE`
for a database error, a missing or broken prompt file, no embedder, and an embedder that
cannot be built for any reason (`get_query_embedder` caught `ModelError` only). Never a
plain 500, never the error's message in the response or the log. The recommend route keeps
its recommendation in the last case (`legal_reasons` `unavailable`).

The client here does not re-raise server errors, so the red run fails on `500 == 503`.
"""

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

from tests.advisor.test_rules_api import user
from tests.rag.test_legal_reasons_api import SITE
from tests.rag.why_fixtures import QUESTION, RECOMMEND, RECORD, WHY, WhyApp, build_app

SECRET = "Musterstraße 7 Geheim"
"""An error message that quotes user input: never in the response or the log."""


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def ask(why: WhyApp) -> Any:
    client = TestClient(why.app, raise_server_exceptions=False)
    return client.post(WHY, json={"record_key": RECORD, "question": QUESTION}, headers=user())


def assert_unavailable(response: Any, caplog: pytest.LogCaptureFixture | None = None) -> None:
    from mkc.api.why import UNAVAILABLE

    assert response.status_code == 503, response.text
    assert response.json() == {"detail": UNAVAILABLE}
    assert SECRET not in response.text
    if caplog is not None:
        for record in caplog.records:
            assert SECRET not in record.getMessage()


def test_a_missing_corpus_table_is_503(why: WhyApp, caplog: pytest.LogCaptureFixture) -> None:
    why.answer_with("unused", [])
    with why.engine.begin() as conn:
        conn.execute(text("alter table chunk rename to chunk_mkc367_away"))
    try:
        with caplog.at_level(logging.DEBUG):
            response = ask(why)
    finally:
        with why.engine.begin() as conn:
            conn.execute(text("alter table chunk_mkc367_away rename to chunk"))

    assert_unavailable(response, caplog)


def test_a_lost_database_connection_is_503(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def lost(*_args: Any, **_kwargs: Any) -> Any:
        raise OperationalError("select", {}, Exception(f"connection lost: {SECRET}"))

    monkeypatch.setattr("mkc.rag.answer.load_concepts", lost)

    with caplog.at_level(logging.DEBUG):
        response = ask(why)

    assert_unavailable(response, caplog)


def test_a_missing_prompt_file_is_503(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The passages are found, so the route reaches the prompt; the folder is empty."""
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])

    response = ask(why)

    assert_unavailable(response)
    assert why.model.seen == [], "no model call without the prompt"


def test_a_prompt_file_without_its_sections_is_503(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "ask_why.v1.md").write_text("# ask why\n\n## System\n\nOnly this.\n", "utf-8")
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])

    response = ask(why)

    assert_unavailable(response)
    assert why.model.seen == []


def test_no_embedder_is_503_with_the_fixed_detail(why: WhyApp) -> None:
    why.embedder = None
    why.silent_model()

    assert_unavailable(ask(why))


def _embedder_cannot_be_built(why: WhyApp, monkeypatch: pytest.MonkeyPatch) -> None:
    """The production dependencies, with the model client a fake and an embedder build that
    fails with an error that is no `ModelError`."""
    from mkc.advisor.api import get_decision_client, get_model_client
    from mkc.api.why import get_query_embedder
    from mkc.models.client import ModelClient
    from mkc.models.types import ModelConfigError

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError(f"embedder setup broke: {SECRET}")

    def no_key(*_args: Any, **_kwargs: Any) -> Any:
        raise ModelConfigError("no decision backend")

    monkeypatch.setattr(ModelClient, "from_settings", lambda *_a, **_k: why.model_client)
    monkeypatch.setattr("mkc.decision.client.DecisionClient.from_settings", no_key)
    monkeypatch.setattr("mkc.rag.embeddings.ProviderEmbedder.from_settings", broken)
    for dependency in (get_query_embedder, get_model_client, get_decision_client):
        del why.app.dependency_overrides[dependency]


def test_an_embedder_that_fails_to_build_for_any_reason_is_503(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    why.silent_model()
    _embedder_cannot_be_built(why, monkeypatch)

    with caplog.at_level(logging.DEBUG):
        response = ask(why)

    assert_unavailable(response, caplog)


def test_an_embedder_that_fails_to_build_keeps_the_recommendation(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _embedder_cannot_be_built(why, monkeypatch)
    client = TestClient(why.app, raise_server_exceptions=False)

    with caplog.at_level(logging.DEBUG):
        response = client.post(RECOMMEND, json=SITE, headers=user())

    assert response.status_code == 200, response.text
    assert SECRET not in response.text
    rec = response.json()
    assert rec["concepts"]
    assert rec["legal_reasons"] == {"status": "unavailable", "passages": []}
    for record in caplog.records:
        assert SECRET not in record.getMessage()
