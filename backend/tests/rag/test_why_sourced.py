"""MKC-52.3 (development agent, coordinator ruling 1): "ask why" with what its model saw.

E7 judges the product's own answers, so it needs the passages and the record that
`answer_why` sent to the model. `answer_why_sourced` returns them next to the answer;
`answer_why` (the route's call) is unchanged and returns the same `GroundedAnswer`.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.rag.test_retriever import ScriptedEmbedder
from tests.rag.why_fixtures import (
    QUESTION,
    RECORD,
    UNRELATED,
    AxisEmbedder,
    WhyApp,
    answering,
    build_app,
)


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    # MKC-365: these tests describe "ask why" with one `explain` call; the reranker (on by
    # default since decision 338) is tested on its own in the test_rerank_* modules.
    monkeypatch.setenv("MKC_RAG_RERANK", "false")
    yield from build_app(database_env, monkeypatch, dim)


def _sourced(why: WhyApp, question: str, client: Any, embedder: Any) -> Any:
    from mkc.rag.answer import answer_why_sourced

    with Session(why.engine) as session:
        return answer_why_sourced(
            session, RECORD, question, client=client, embedder=embedder, decisions=None
        )


def test_the_sent_passages_are_the_ones_in_the_models_prompt(why: WhyApp) -> None:
    cited = why.ids["§ 14a Abs. 2"]
    client, model = answering("Wegen Modul 2.", [cited], cites_record=True)
    result = _sourced(why, QUESTION, client, ScriptedEmbedder(why.dim))
    assert result.answer.status == "answered"
    assert [p.chunk_id for p in result.answer.passages] == [cited]
    (messages,) = model.seen
    prompt = str(messages[-1].content)
    assert result.sent, "the relevant passages"
    assert len(result.sent) == prompt.count("<retrieved_passage>")
    blocks = [chunk.as_prompt_data() for chunk in result.sent]
    assert all(block in prompt for block in blocks)
    assert [prompt.index(b) for b in blocks] == sorted(prompt.index(b) for b in blocks)
    assert why.ids["§ 99 Abs. 1"] not in {c.chunk_id for c in result.sent}, "below the floor"
    assert result.record["record_key"] == RECORD
    assert '"record_key": "' + RECORD in prompt


def test_the_route_function_returns_the_same_answer(why: WhyApp) -> None:
    from mkc.rag.answer import answer_why

    cited = why.ids["§ 14a Abs. 1"]
    sourced = _sourced(why, QUESTION, answering("A.", [cited])[0], ScriptedEmbedder(why.dim))
    with Session(why.engine) as session:
        plain = answer_why(
            session,
            RECORD,
            QUESTION,
            client=answering("A.", [cited])[0],
            embedder=ScriptedEmbedder(why.dim),
            decisions=None,
        )
    assert plain == sourced.answer


def test_nothing_relevant_sends_nothing(why: WhyApp) -> None:
    why.silent_model()
    result = _sourced(why, UNRELATED, why.model_client, AxisEmbedder(why.dim))
    assert result.answer.status == "not_covered"
    assert result.sent == ()
    assert why.model.seen == []


def test_an_answer_grounding_refuses_still_names_what_was_sent(why: WhyApp) -> None:
    client, _model = answering("Ohne Beleg.", [])
    result = _sourced(why, QUESTION, client, ScriptedEmbedder(why.dim))
    assert result.answer.status == "not_covered"
    assert result.sent, "the model was asked: its passages are known"
