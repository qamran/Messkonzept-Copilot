"""MKC-59 (rulings D1 and D2): the reranker in the "ask why" pipeline, behind `MKC_RAG_RERANK`.

The switch is read from the environment at call time (`monkeypatch.setenv`). The harness is
the product's own `answer_why_sourced` over the corpus of `why_fixtures` (four chunks: `§ 14a
Abs. 1` and `Abs. 2` named by the question, the injection passage `§ 30 Abs. 1` above the
floor, `§ 99 Abs. 1` below it) with a real `ModelClient` whose fake model answers both the
reranker (`Reranking.chunk_ids`) and the answer (`AnswerDraft`). The fake reranker reverses
the passages it is given and always puts `§ 99 Abs. 1` first when it sees it.

- Off (unset or `false`): one model call, role `explain`; the passages sent are the
  retriever's relevant chunks in its order (today's behaviour; a green guard before MKC-59).
- On: one `rerank` call, then `explain`; the passages sent are in the reranker's order, and
  the relevance floor still drops `§ 99 Abs. 1` whatever rank the reranker gives it (the
  reranker comes before the floor's cut or after it: either way nothing below it is sent).
- On, the reranker fails: the hybrid order, the answer is still `answered`, one warning.
- `retrieve()` itself never reranks: on or off, the same chunks in the same order (E7's
  hybrid arm stays the baseline). The legal reasons, called as today (no model client),
  give the same result on and off and never fail.
"""

import json
import logging
import re
from collections.abc import Iterator
from typing import Any, cast

import pytest
from langchain_core.messages import BaseMessage
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from mkc.models.client import CallTrace, ModelClient
from mkc.models.types import TransientModelError
from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv
from tests.eval.e7_fixtures import judge_model
from tests.models.test_client import Built, config
from tests.rag.test_retriever import ScriptedEmbedder
from tests.rag.why_fixtures import QUESTION, RECORD, WhyApp, build_app

SWITCH = "MKC_RAG_RERANK"


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    monkeypatch.delenv(SWITCH, raising=False)
    yield from build_app(database_env, monkeypatch, dim)


def _ids_in(messages: list[BaseMessage]) -> list[int]:
    joined = "\n".join(str(m.content) for m in messages)
    blocks = re.findall(r"<retrieved_passage>(.*?)</retrieved_passage>", joined, re.S)
    return [json.loads(block)["chunk_id"] for block in blocks]


class Fake:
    """The fake model behind one `ModelClient`: what each call saw and what it answered."""

    def __init__(self, why: WhyApp, rerank_error: Exception | None = None) -> None:
        self.below = why.ids["§ 99 Abs. 1"]
        self.cited = why.ids["§ 14a Abs. 2"]
        self.rerank_error = rerank_error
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
            if self.rerank_error is not None:
                raise self.rerank_error
            order = list(reversed(ids))
            if self.below in order:
                order = [self.below] + [i for i in order if i != self.below]
            return {"chunk_ids": order}
        if "passage_ids" in fields:
            self.answered.append(ids)
            return {"text": "Wegen Modul 2.", "passage_ids": [self.cited], "cites_record": True}
        raise AssertionError(f"unexpected schema {sorted(fields)}")

    @property
    def roles(self) -> list[str]:
        return [t.role for t in self.traces]


def _sourced(why: WhyApp, fake: Fake) -> Any:
    from mkc.rag.answer import answer_why_sourced

    with Session(why.engine) as session:
        return answer_why_sourced(
            session,
            RECORD,
            QUESTION,
            client=fake.client,
            embedder=ScriptedEmbedder(why.dim),
            decisions=None,
        )


def _hybrid_relevant(why: WhyApp) -> list[int]:
    """The oracle: the retriever's chunks for the question that pass the floor, in its order."""
    from mkc.rag.answer import WHY_K, is_relevant
    from mkc.rag.retriever import retrieve

    with Session(why.engine) as session:
        chunks = retrieve(QUESTION, WHY_K, session=session, embedder=ScriptedEmbedder(why.dim))
    return [c.chunk_id for c in chunks if is_relevant(c, 0.5)]


# --- off: today's behaviour -----------------------------------------------------------------


@pytest.mark.parametrize("value", ["false"], ids=["false"])  # MKC-365: unset is on now
def test_off_makes_no_rerank_call_and_keeps_the_hybrid_order(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    """A green guard before MKC-59: the switch off is today's pipeline."""
    if value is not None:
        monkeypatch.setenv(SWITCH, value)
    fake = Fake(why)
    result = _sourced(why, fake)
    hybrid = _hybrid_relevant(why)
    assert len(hybrid) == 3 and why.ids["§ 99 Abs. 1"] not in hybrid
    assert fake.roles == ["explain"]
    assert fake.reranked == []
    assert [c.chunk_id for c in result.sent] == hybrid
    assert fake.answered == [hybrid]
    assert result.answer.status == "answered"


# --- on: the reranker's order ---------------------------------------------------------------


def test_on_reranks_once_before_the_answer(why: WhyApp, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(SWITCH, "true")
    fake = Fake(why)
    result = _sourced(why, fake)
    hybrid = _hybrid_relevant(why)
    assert fake.roles == ["rerank", "explain"]
    assert len(fake.reranked) == 1
    expected = list(reversed(hybrid))
    assert [c.chunk_id for c in result.sent] == expected
    assert fake.answered == [expected], "the answer's prompt has the reranked order"
    assert result.answer.status == "answered"


def test_on_the_floor_still_drops_what_the_reranker_puts_first(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(SWITCH, "true")
    fake = Fake(why)
    result = _sourced(why, fake)
    below = why.ids["§ 99 Abs. 1"]
    assert below not in [c.chunk_id for c in result.sent]
    assert below not in fake.answered[0]
    (seen,) = fake.reranked
    assert set(seen) <= set(why.ids.values())
    assert set(_hybrid_relevant(why)) <= set(seen), "every relevant passage is reranked"


def test_on_the_reranker_sees_the_injection_only_as_data(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(SWITCH, "true")
    fake = Fake(why)
    _sourced(why, fake)
    rerank_call = fake.model.seen[0]
    joined = "\n".join(str(m.content) for m in rerank_call)
    assert joined.count("<retrieved_passage>") == joined.count("</retrieved_passage>")
    assert joined.count("<retrieved_passage>") == len(fake.reranked[0])


# --- on, the reranker fails: the hybrid order -----------------------------------------------


def test_on_a_failed_rerank_keeps_the_hybrid_order_and_answers(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv(SWITCH, "true")
    fake = Fake(why, rerank_error=TransientModelError("provider down"))
    with caplog.at_level(logging.WARNING):
        result = _sourced(why, fake)
    hybrid = _hybrid_relevant(why)
    assert fake.roles == ["rerank", "explain"]
    assert fake.traces[0].error is not None and fake.traces[1].error is None
    assert [c.chunk_id for c in result.sent] == hybrid
    assert fake.answered == [hybrid]
    assert result.answer.status == "answered"
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("rerank" in w.lower() and "TransientModelError" in w for w in warnings)
    assert QUESTION not in caplog.text


# --- the retriever and the legal reasons ----------------------------------------------------


def test_the_retriever_itself_never_reranks(why: WhyApp, monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.rag.retriever import retrieve

    def run() -> list[Any]:
        with Session(why.engine) as session:
            return retrieve(QUESTION, 5, session=session, embedder=ScriptedEmbedder(why.dim))

    off = run()
    monkeypatch.setenv(SWITCH, "true")
    assert run() == off


def test_the_legal_reasons_called_as_today_are_unchanged_and_never_fail(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.rag.answer import find_legal_reasons

    site = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2)

    def run() -> Any:
        with Session(why.engine) as session, session.begin():
            return find_legal_reasons(
                session, site, embedder=ScriptedEmbedder(why.dim), decisions=None
            )

    off = run()
    assert off.status == "found"
    monkeypatch.setenv(SWITCH, "true")
    assert run() == off
