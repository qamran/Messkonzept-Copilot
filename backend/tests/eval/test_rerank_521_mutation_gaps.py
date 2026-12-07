"""MKC-521 mutation pass (test agent): gap tests for the mutants the other tests let live.

- M3: `rerank` reads its prompt before the `try`, so a missing `rerank.v1` still raises
  (`PromptUnavailableError`, no model call) rather than being swallowed as a failed call
  (the module docstring says so).
- M4, M7: the catch-alls catch `Exception`, never `BaseException`: a `KeyboardInterrupt`
  (Ctrl-C in a live `mkc eval e7 --rerank`) stops `rerank` and E7's reranked arm.
- M9: `rerank.v1` is listed when any question's pool reached the reranker, not only the
  last question's.
- M10: the meter records the role of a failed call too, so a `rerank` call that fails on the
  "ask why" path still lists `rerank.v1` under `--judge`.
- M14: `prompt_versions` is sorted.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from mkc.models.types import TransientModelError
from tests.eval import e7_fixtures as fx
from tests.eval import test_e7_product_path as pp
from tests.eval.test_e7_rerank_521 import Raising, _respond
from tests.eval.test_e7_rerank_pool import D1, _run
from tests.rag.test_rerank import CHUNKS, QUERY, _client
from tests.rag.why_fixtures import WhyApp, build_app

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file

SWITCH = "MKC_RAG_RERANK"


@pytest.fixture(autouse=True)
def _defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_RAG_RERANK_POOL", raising=False)
    monkeypatch.delenv(SWITCH, raising=False)


# --- M3: the prompt is read before the try --------------------------------------------------


def test_rerank_without_its_prompt_raises_before_any_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.rag.answer import PromptUnavailableError
    from mkc.rag.rerank import rerank

    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))
    client, model = _client(lambda ids: ids)
    with pytest.raises(PromptUnavailableError):
        rerank(QUERY, CHUNKS, client=client)
    assert model.seen == []


# --- M4, M7: Ctrl-C is never swallowed ------------------------------------------------------


def test_rerank_lets_a_keyboard_interrupt_through() -> None:
    from mkc.models.client import ModelClient
    from mkc.rag.rerank import rerank
    from tests.models.test_client import Built, config

    def respond(_fields: set[str], _messages: list[Any]) -> dict[str, Any]:
        raise KeyboardInterrupt

    model = fx.judge_model(respond)
    client = ModelClient(config(), Built(model), mode="live")  # type: ignore[arg-type]
    with pytest.raises(KeyboardInterrupt):
        rerank(QUERY, CHUNKS, client=client)


def test_the_reranked_arm_lets_a_keyboard_interrupt_through(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    with pytest.raises(KeyboardInterrupt):
        _run(e7_session, questions_file, dim, Raising(KeyboardInterrupt()))  # type: ignore[arg-type]


# --- M9: any question's call lists rerank.v1 ------------------------------------------------


def test_rerank_v1_is_listed_when_only_an_earlier_question_reached_the_reranker(
    e7_session: Session, questions_file: Path, dim: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """d1 gets its whole pool, d2 (scored after d1) a pool of one: one call, listed."""
    from mkc.eval import e7
    from mkc.rag.retriever import retrieve as real

    def retrieve(question: str, k: int, **kwargs: Any) -> Any:
        found = real(question, k, **kwargs)
        return found[:1] if k == 20 and question != D1 else found

    monkeypatch.setattr("mkc.eval.e7.retrieve", retrieve)
    client, model = _client(lambda ids: ids)
    result = _run(e7_session, questions_file, dim, e7.model_reranker(client))
    assert len(model.seen) == 1, "only d1's pool reached the reranker"
    assert "rerank.v1" in result.prompt_versions


# --- M10: a failed rerank call on the "ask why" path is still listed ------------------------


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def test_a_failed_rerank_call_under_judge_still_lists_rerank_v1(
    why: WhyApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.eval import e7

    monkeypatch.setenv(SWITCH, "true")
    path = tmp_path / "questions.yaml"
    path.write_text(pp.QUESTIONS, encoding="utf-8")
    inner = _respond()

    def respond(fields: set[str], messages: list[Any]) -> dict[str, Any]:
        if "chunk_ids" in fields:
            raise TransientModelError("down")
        return dict(inner(fields, messages))

    result, meter, traces = pp._run(why, path, fx.judge_model(respond))
    report = e7.e7_report(result, calls=meter)
    assert [t for t in traces if t.role == "rerank"], "a rerank call was made"
    assert "rerank.v1" in report["prompt_versions"]


# --- M14: sorted ----------------------------------------------------------------------------


def test_prompt_versions_are_sorted(
    why: WhyApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.eval import e7

    monkeypatch.setenv(SWITCH, "true")
    path = tmp_path / "questions.yaml"
    path.write_text(pp.QUESTIONS, encoding="utf-8")
    result, meter, _traces = pp._run(why, path, fx.judge_model(_respond()))
    versions = e7.e7_report(result, calls=meter)["prompt_versions"]
    assert "rerank.v1" in versions and versions == sorted(versions)
