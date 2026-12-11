"""MKC-59 (coordinator rulings D7, D10 and D12): the reranker's pool, its fallback and its prompt
on the "ask why" path. The development agent's red tests, next to the test agent's
`test_rerank_why.py`.

- D7: with `MKC_RAG_RERANK` on, the hybrid search fetches a pool of `MKC_RAG_RERANK_POOL`
  candidates (default 20, 1 to 20; at least k is fetched), the reranker orders the whole pool,
  the result is cut to k, and only then the relevance floor applies (ruling D1: before the
  floor's cut). Off, the search fetches k, as today.
- D10: on the product path every `ModelError` falls back to the hybrid order: the same
  passages as with the switch off, one warning, the answer still answered.
- D12: with the switch on, a missing `rerank.v1` prompt fails before any spend (no embedding,
  no model call), as decision 185 does for "ask why"; off, it is not needed.

`WHY_K` is set to 2 here, so the four-chunk corpus of `why_fixtures` is larger than k.
"""

import json
import logging
import re
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from langchain_core.messages import BaseMessage
from pydantic import ValidationError
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from mkc.models.client import CallTrace, ModelClient
from mkc.models.types import ModelError, ReplayMiss, TransientModelError
from tests.eval.e7_fixtures import judge_model
from tests.models.test_client import Built, config
from tests.rag.test_retriever import ScriptedEmbedder
from tests.rag.why_fixtures import QUESTION, RECORD, WhyApp, build_app

SWITCH = "MKC_RAG_RERANK"
POOL = "MKC_RAG_RERANK_POOL"
PROMPTS = Path(__file__).resolve().parents[2] / "prompts"
K = 2


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    monkeypatch.setenv(SWITCH, "false")  # MKC-365: off unless a test turns it on (default on)
    monkeypatch.delenv(POOL, raising=False)
    monkeypatch.setattr("mkc.rag.answer.WHY_K", K)
    yield from build_app(database_env, monkeypatch, dim)


@pytest.fixture
def fetched(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The k of every hybrid search the "ask why" path makes."""
    from mkc.rag import answer

    ks: list[int] = []
    real = answer.retrieve

    def spy(query: str, k: int = 5, **kwargs: Any) -> Any:
        ks.append(k)
        return real(query, k, **kwargs)

    monkeypatch.setattr("mkc.rag.answer.retrieve", spy)
    return ks


def _ids_in(messages: list[BaseMessage]) -> list[int]:
    joined = "\n".join(str(m.content) for m in messages)
    blocks = re.findall(r"<retrieved_passage>(.*?)</retrieved_passage>", joined, re.S)
    return [json.loads(block)["chunk_id"] for block in blocks]


class Fake:
    """One `ModelClient` over a fake model: the reranker answers `order(ids seen)` (or raises
    `error`), the answer cites the first passage it gets."""

    def __init__(
        self, order: Callable[[list[int]], list[int]], error: Exception | None = None
    ) -> None:
        self.order, self.error = order, error
        self.reranked: list[list[int]] = []
        self.answered: list[list[int]] = []
        self.traces: list[CallTrace] = []
        self.model = judge_model(self.respond)
        self.client = ModelClient(
            config(), Built(cast(Any, self.model)), mode="live", tracers=[self.traces.append]
        )

    def respond(self, fields: set[str], messages: list[BaseMessage]) -> dict[str, Any]:
        ids = _ids_in(messages)
        if "chunk_ids" in fields:
            self.reranked.append(ids)
            if self.error is not None:
                raise self.error
            return {"chunk_ids": self.order(ids)}
        self.answered.append(ids)
        return {"text": "Wegen § 14a.", "passage_ids": ids[:1], "cites_record": False}


def _sourced(why: WhyApp, fake: Fake, embedder: ScriptedEmbedder | None = None) -> Any:
    from mkc.rag.answer import answer_why_sourced

    with Session(why.engine) as session:
        return answer_why_sourced(
            session,
            RECORD,
            QUESTION,
            client=fake.client,
            embedder=embedder or ScriptedEmbedder(why.dim),
            decisions=None,
        )


def _hybrid(why: WhyApp, k: int) -> list[int]:
    from mkc.rag.retriever import retrieve

    with Session(why.engine) as session:
        found = retrieve(QUESTION, k, session=session, embedder=ScriptedEmbedder(why.dim))
    return [c.chunk_id for c in found]


# --- the pool setting -----------------------------------------------------------------------


def test_the_pool_is_twenty_by_default_and_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.config import Settings

    monkeypatch.delenv(POOL, raising=False)
    assert Settings().rag_rerank_pool == 20
    monkeypatch.setenv(POOL, "")
    assert Settings().rag_rerank_pool == 20
    monkeypatch.setenv(POOL, "7")
    assert Settings().rag_rerank_pool == 7
    for bad in ("0", "21"):
        monkeypatch.setenv(POOL, bad)
        with pytest.raises(ValidationError):
            Settings()


def test_the_env_example_lists_the_pool_empty() -> None:
    lines = (Path(__file__).resolve().parents[3] / ".env.example").read_text("utf-8").splitlines()
    assert f"{POOL}=" in lines


# --- D7: off fetches k, on fetches the pool -------------------------------------------------


def test_off_fetches_k_and_no_pool(why: WhyApp, fetched: list[int]) -> None:
    fake = Fake(lambda ids: ids)
    result = _sourced(why, fake)
    assert fetched == [K]
    assert fake.reranked == []
    assert [c.chunk_id for c in result.sent] == _hybrid(why, K)


@pytest.mark.parametrize(
    ("pool", "expected"), [(None, 20), ("4", 4), ("1", K)], ids=["default", "four", "below-k"]
)
def test_on_fetches_the_pool_at_least_k(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, fetched: list[int], pool: str | None,
    expected: int,
) -> None:  # fmt: skip
    monkeypatch.setenv(SWITCH, "true")
    if pool is not None:
        monkeypatch.setenv(POOL, pool)
    _sourced(why, Fake(lambda ids: ids))
    assert fetched == [expected]


def test_on_the_whole_pool_is_reranked_then_cut_to_k(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The reranker lifts `§ 30 Abs. 1`, outside the hybrid top k, into the answer's passages."""
    monkeypatch.setenv(SWITCH, "true")
    monkeypatch.setenv(POOL, "4")
    lifted = why.ids["§ 30 Abs. 1"]
    top = _hybrid(why, K)
    assert lifted not in top, "the test needs a relevant chunk outside the hybrid top k"
    fake = Fake(lambda ids: [lifted] + [i for i in ids if i != lifted])
    result = _sourced(why, fake)
    assert fake.reranked == [_hybrid(why, 4)], "the reranker sees the pool in hybrid order"
    assert [c.chunk_id for c in result.sent] == [lifted, top[0]]
    assert fake.answered == [[lifted, top[0]]]


def test_on_the_floor_applies_after_the_cut(why: WhyApp, monkeypatch: pytest.MonkeyPatch) -> None:
    """A chunk below the floor that the reranker puts first takes a place in the top k and is
    then dropped by the floor: the floor never refills the cut (ruling D1)."""
    monkeypatch.setenv(SWITCH, "true")
    monkeypatch.setenv(POOL, "4")
    below = why.ids["§ 99 Abs. 1"]
    fake = Fake(lambda ids: [below] + [i for i in ids if i != below])
    result = _sourced(why, fake)
    assert [c.chunk_id for c in result.sent] == [_hybrid(why, 4)[0]]


# --- D10: every model error keeps today's passages ------------------------------------------


@pytest.mark.parametrize(
    "error",
    [TransientModelError("down"), ReplayMiss("no reply"), ModelError("bad")],
    ids=["transient", "replay-miss", "model-error"],
)
def test_a_failed_rerank_sends_what_the_switch_off_sends(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
    error: ModelError,
) -> None:  # fmt: skip
    off = _sourced(why, Fake(lambda ids: ids))
    monkeypatch.setenv(SWITCH, "true")
    monkeypatch.setenv(POOL, "4")
    fake = Fake(lambda ids: ids, error=error)
    with caplog.at_level(logging.WARNING):
        on = _sourced(why, fake)
    assert len(fake.reranked) == 1
    assert [c.chunk_id for c in on.sent] == [c.chunk_id for c in off.sent]
    assert on.answer.status == "answered"
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and type(error).__name__ in warnings[0].getMessage()


# --- D12: the rerank prompt is checked before any spend -------------------------------------


@pytest.fixture
def without_rerank_prompt(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A prompts folder with "ask why"'s prompt only."""
    shutil.copy(PROMPTS / "ask_why.v1.md", tmp_path / "ask_why.v1.md")
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))
    return tmp_path


def test_on_a_missing_rerank_prompt_fails_before_any_spend(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, without_rerank_prompt: Path
) -> None:
    from mkc.rag.answer import PromptUnavailableError

    monkeypatch.setenv(SWITCH, "true")
    fake = Fake(lambda ids: ids)
    embedder = ScriptedEmbedder(why.dim)
    with pytest.raises(PromptUnavailableError):
        _sourced(why, fake, embedder)
    assert embedder.queries == [], "the query was embedded before the prompt was read"
    assert fake.traces == [] and fake.model.seen == []


def test_off_needs_no_rerank_prompt(why: WhyApp, without_rerank_prompt: Path) -> None:
    fake = Fake(lambda ids: ids)
    result = _sourced(why, fake)
    assert result.answer.status == "answered"
    assert [t.role for t in fake.traces] == ["explain"]


# --- nothing relevant: no rerank call -------------------------------------------------------


def test_on_a_pool_with_nothing_relevant_makes_no_call(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every candidate below the floor: nothing can be sent, so nothing is spent, as with the
    switch off ("not covered" with no model call)."""
    from mkc.rag.answer import answer_why_sourced
    from tests.rag.why_fixtures import UNRELATED, AxisEmbedder

    monkeypatch.setenv(SWITCH, "true")
    fake = Fake(lambda ids: ids)
    with Session(why.engine) as session:
        result = answer_why_sourced(
            session, RECORD, UNRELATED, client=fake.client, embedder=AxisEmbedder(why.dim),
            decisions=None,
        )  # fmt: skip
    assert result.answer.status == "not_covered"
    assert fake.traces == [] and fake.model.seen == []
