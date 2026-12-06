"""MKC-521 item 1 (PR #519 review note 1, lane ruling D-1): the reranker falls back on every
exception, not only on a `ModelError`.

`ModelClient` passes a provider error it does not classify on unchanged (`classify_error`: a
400, a 403, a bug stays as it is). Before this ticket such an error in the rerank call
propagated, so with `MKC_RAG_RERANK` on "ask why" failed where the switch off answers. Now
`rerank` catches every `Exception` with one warning naming the error's class only, as
`screen()` and `find_legal_reasons` in the same package do.

Pinned:

- `rerank(query, chunks, *, client)` with a non-`ModelError` from the model (a `RuntimeError`,
  a provider-like error with `status_code` 400) gives `chunks` back in their hybrid order and
  logs exactly one warning naming the class; the log quotes neither the query nor the
  error's message.
- On the product path (`answer_why_sourced`, switch on) the same error sends what the switch
  off sends and the answer is answered; the `/api/advisor/why` route answers 200.

The error goes through a real `ModelClient` over the fake chat model, so the test also shows
the client passes it on as it is.
"""

import logging
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy.engine import URL

from tests.advisor.test_rules_api import user
from tests.rag.test_rerank import CHUNKS, QUERY, _client
from tests.rag.test_rerank_pool import POOL, SWITCH, Fake, _sourced
from tests.rag.why_fixtures import QUESTION, RECORD, WHY, WhyApp, build_app

SECRET = "sk-or-v1-geheim"


class ProviderBadRequest(Exception):
    """A provider error `classify_error` does not map (HTTP 400): it stays as it is."""

    status_code = 400


def _errors() -> list[Exception]:
    """Each message carries the query and a secret: the warning must quote neither."""
    return [
        RuntimeError(f"bug for {QUERY} with {SECRET}"),
        ProviderBadRequest(f"400 prompt too long: {QUERY} {SECRET}"),
    ]


ERRORS = pytest.mark.parametrize("error", _errors(), ids=["runtime-error", "provider-400"])


# --- the reranker itself --------------------------------------------------------------------


@ERRORS
def test_any_exception_gives_the_hybrid_order_and_one_class_only_warning(
    error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    from mkc.rag.rerank import rerank

    client, model = _client(error)
    with caplog.at_level(logging.INFO):
        result = rerank(QUERY, CHUNKS, client=client)
    assert len(model.seen) == 1, "one rerank call was made"
    assert result == CHUNKS
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    message = warnings[0].getMessage()
    assert "rerank" in message.lower() and type(error).__name__ in message
    assert "Wärmepumpe" not in caplog.text, "the log never quotes the query"
    assert SECRET not in caplog.text, "the log never quotes the error's message"


# --- the "ask why" path ---------------------------------------------------------------------


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    monkeypatch.delenv(SWITCH, raising=False)
    monkeypatch.delenv(POOL, raising=False)
    monkeypatch.setattr("mkc.rag.answer.WHY_K", 2)
    yield from build_app(database_env, monkeypatch, dim)


@ERRORS
def test_on_any_exception_sends_what_the_switch_off_sends(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
    error: Exception,
) -> None:  # fmt: skip
    off = _sourced(why, Fake(lambda ids: ids))
    monkeypatch.setenv(SWITCH, "true")
    monkeypatch.setenv(POOL, "4")
    fake = Fake(lambda ids: ids, error=error)
    with caplog.at_level(logging.WARNING):
        on = _sourced(why, fake)
    assert len(fake.reranked) == 1, "the rerank call was made"
    assert [c.chunk_id for c in on.sent] == [c.chunk_id for c in off.sent]
    assert on.answer.status == "answered"
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and type(error).__name__ in warnings[0].getMessage()
    assert SECRET not in caplog.text


@ERRORS
def test_the_why_route_answers_when_the_rerank_call_fails(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    monkeypatch.setenv(SWITCH, "true")
    monkeypatch.setenv(POOL, "4")
    fake = Fake(lambda ids: ids, error=error)
    why.model_client = fake.client
    response: Any = why.client.post(
        WHY, json={"record_key": RECORD, "question": QUESTION}, headers=user()
    )
    assert len(fake.reranked) == 1, "the rerank call was made"
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "answered"
