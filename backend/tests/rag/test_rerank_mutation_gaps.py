"""MKC-59 mutation pass: gap tests for the reranker's survivors that matter.

- M6 (`len(chunks) < 2` made `< 3`): no test reranked exactly two chunks, so the reranker
  could skip its call for two. Two chunks are one call and the model's order.
- M9 (the bad-schema `ModelError` made a `ValueError`): the live client already rejects a
  reply that does not parse, so the wrap in `rerank_strict` is reached only when a reply's
  `parsed` comes back unchecked (a replay store returns its recorded reply as it is). Such a
  reply is a `ModelError` for `rerank_strict` (E7 counts it as `bad_reply`) and the hybrid
  order with one warning for `rerank`; it never fails the answer.
- M17 (the rerank prompt read after the `embedder is None` check): with the switch on, no
  embedder and no `rerank.v1`, the prompt error comes first, the order decision 185 pins for
  "ask why"'s own prompt (`test_why_prompt_first_mutation_gaps.py`).
"""

import logging
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from mkc.models.client import CallTrace, ModelClient
from mkc.models.types import Message, ModelError, ModelReply, Role, Usage
from tests.rag.test_rerank import CHUNKS, QUERY, _client
from tests.rag.test_rerank_pool import SWITCH, Fake, without_rerank_prompt
from tests.rag.why_fixtures import QUESTION, RECORD, WhyApp, build_app

__all__ = ["without_rerank_prompt"]  # a fixture, used by name below


def test_two_chunks_are_one_call_in_the_models_order() -> None:
    from mkc.rag.rerank import rerank

    traces: list[CallTrace] = []
    client, _model = _client(lambda ids: list(reversed(ids)), traces)
    result = rerank(QUERY, CHUNKS[:2], client=client)
    assert [t.role for t in traces] == ["rerank"]
    assert [c.chunk_id for c in result] == [12, 11]


def _unchecked(parsed: dict[str, Any] | None) -> ModelClient:
    """A client whose `chat_structured` returns `parsed` unchecked, as a replay store does."""
    client, _model = _client(lambda ids: ids)

    def replayed(role: Role, messages: Sequence[Message], schema: Any, **_: Any) -> ModelReply:
        return ModelReply(
            text="",
            usage=Usage(input_tokens=1, output_tokens=1, cost_eur=0.0),
            model_id="openrouter:a/cheap",
            latency_ms=0,
            parsed=parsed,
        )

    client.chat_structured = replayed  # type: ignore[method-assign]
    return client


BAD_REPLIES = [None, {"chunk_ids": "erst 13, dann 11"}, {"order": [13, 11, 12]}]


@pytest.mark.parametrize("parsed", BAD_REPLIES, ids=["none", "not-a-list", "wrong-field"])
def test_an_unchecked_bad_reply_is_a_model_error(parsed: dict[str, Any] | None) -> None:
    from mkc.rag.rerank import rerank_strict

    with pytest.raises(ModelError):
        rerank_strict(QUERY, CHUNKS, client=_unchecked(parsed))


@pytest.mark.parametrize("parsed", BAD_REPLIES, ids=["none", "not-a-list", "wrong-field"])
def test_an_unchecked_bad_reply_keeps_the_hybrid_order(
    parsed: dict[str, Any] | None, caplog: pytest.LogCaptureFixture
) -> None:
    from mkc.rag.rerank import rerank

    with caplog.at_level(logging.WARNING):
        result = rerank(QUERY, CHUNKS, client=_unchecked(parsed))
    assert result == CHUNKS
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and "ModelError" in warnings[0].getMessage()


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def test_on_a_missing_rerank_prompt_is_reported_before_a_missing_embedder(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, without_rerank_prompt: Path
) -> None:
    from mkc.rag.answer import PromptUnavailableError, answer_why_sourced

    monkeypatch.setenv(SWITCH, "true")
    fake = Fake(lambda ids: ids)
    with Session(why.engine) as session, pytest.raises(PromptUnavailableError):
        answer_why_sourced(
            session, RECORD, QUESTION, client=fake.client, embedder=None, decisions=None
        )
    assert fake.traces == [] and fake.model.seen == []
