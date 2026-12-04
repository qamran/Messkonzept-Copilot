"""MKC-392 item 1 (PR #385 review note 1): "ask why" reads its prompt before it spends.

Pinned (lane D brief, MKC-392 ruling 2):

- `answer_why` reads and checks its prompt (`load_prompt`, `MKC_PROMPTS_DIR`) before the query
  embedding and the guard decisions. A missing or broken prompt raises
  `PromptUnavailableError` with no embedding, no guard decision and no chat-model call; the
  route `POST /api/advisor/why` answers 503 with `mkc.api.why.UNAVAILABLE`.
- That holds with no relevant passage too: a broken prompt is 503, never 200 `not_covered`.
- Guards (green today): a good prompt still answers with one query embedding; an unknown
  record is still 404 before the prompt is read (`test_legal_reasons_deadline_gaps.py`).

Today the prompt is read in `build_messages`, after the retrieval and the guard, so the red
run fails on the embedding and guard counts (and on `200 == 503` for the uncovered case).
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.test_rules_api import user
from tests.rag.test_legal_reasons_deadline import decisions
from tests.rag.test_legal_reasons_deadline_gaps import CountingGuard
from tests.rag.test_retriever import ScriptedEmbedder
from tests.rag.why_fixtures import QUESTION, RECORD, UNRELATED, WHY, AxisEmbedder, WhyApp, build_app


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def no_prompt(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """An empty prompts folder: the prompt file is missing."""
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(folder))


def broken_prompt(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """A prompt file without its "Instruction" section."""
    (folder / "ask_why.v1.md").write_text("# ask why\n\n## System\n\nOnly this.\n", "utf-8")
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(folder))


BREAKS = {"missing": no_prompt, "without-sections": broken_prompt}


def ask(why: WhyApp, question: str = QUESTION) -> Any:
    client = TestClient(why.app, raise_server_exceptions=False)
    return client.post(WHY, json={"record_key": RECORD, "question": question}, headers=user())


def assert_503(response: Any) -> None:
    from mkc.api.why import UNAVAILABLE

    assert response.status_code == 503, response.text
    assert response.json() == {"detail": UNAVAILABLE}


@pytest.mark.parametrize("name", list(BREAKS))
def test_a_broken_prompt_is_503_before_any_embedding_or_guard_call(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    BREAKS[name](monkeypatch, tmp_path)
    embedder = ScriptedEmbedder(why.dim)
    guard = CountingGuard()
    why.embedder = embedder
    why.decisions = decisions(guard)
    why.silent_model()

    response = ask(why)

    assert_503(response)
    assert embedder.queries == [], f"{name}: the query was embedded before the prompt was read"
    assert guard.calls == 0, f"{name}: {guard.calls} guard decisions before the prompt was read"
    assert why.model.seen == [], f"{name}: a model call without the prompt"


@pytest.mark.parametrize("name", list(BREAKS))
def test_a_broken_prompt_is_503_even_when_nothing_is_relevant(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    """No relevant passage would answer 200 `not_covered`; the broken prompt comes first."""
    BREAKS[name](monkeypatch, tmp_path)
    embedder = AxisEmbedder(why.dim)
    why.embedder = embedder
    why.silent_model()

    response = ask(why, UNRELATED)

    assert_503(response)
    assert embedder.queries == [], f"{name}: the query was embedded before the prompt was read"


def test_answer_why_raises_before_it_embeds(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The function itself, not only the route: `PromptUnavailableError`, nothing spent."""
    from mkc.rag.answer import PromptUnavailableError, answer_why

    no_prompt(monkeypatch, tmp_path)
    embedder = ScriptedEmbedder(why.dim)
    guard = CountingGuard()
    why.silent_model()
    assert why.model_client is not None

    with Session(why.engine) as session, pytest.raises(PromptUnavailableError):
        answer_why(
            session,
            RECORD,
            QUESTION,
            client=why.model_client,
            embedder=embedder,
            decisions=decisions(guard),
        )

    assert embedder.queries == []
    assert guard.calls == 0
    assert why.model.seen == []


# --- guards: green today, must stay green ----------------------------------------------------


def test_a_good_prompt_still_answers_with_one_embedding(why: WhyApp) -> None:
    embedder = ScriptedEmbedder(why.dim)
    why.embedder = embedder
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])

    response = ask(why)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "answered"
    assert len(embedder.queries) == 1


def test_a_good_prompt_and_nothing_relevant_is_still_not_covered(why: WhyApp) -> None:
    why.embedder = AxisEmbedder(why.dim)
    why.silent_model()

    response = ask(why, UNRELATED)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "not_covered"
