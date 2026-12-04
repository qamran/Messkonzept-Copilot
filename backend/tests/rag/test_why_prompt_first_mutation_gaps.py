"""MKC-392 mutation pass: a gap test for item 1 ("ask why" reads its prompt first).

Mutant M1 moved `load_prompt()` after the `embedder is None` check in `answer_why_sourced`;
the route still answers 503 either way, so every test passed. `answer_why`'s docstring pins
the order (decision 185): `UnknownRecordError`, then `PromptUnavailableError`, then
`EmbedderUnavailableError`. With no embedder and a missing prompt, the prompt error comes
first.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.rag.test_legal_reasons_deadline import decisions
from tests.rag.test_legal_reasons_deadline_gaps import CountingGuard
from tests.rag.why_fixtures import QUESTION, RECORD, WhyApp, build_app


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def test_a_missing_prompt_is_reported_before_a_missing_embedder(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.rag.answer import PromptUnavailableError, answer_why

    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))
    guard = CountingGuard()
    why.silent_model()
    assert why.model_client is not None

    with Session(why.engine) as session, pytest.raises(PromptUnavailableError):
        answer_why(
            session,
            RECORD,
            QUESTION,
            client=why.model_client,
            embedder=None,
            decisions=decisions(guard),
        )

    assert guard.calls == 0
    assert why.model.seen == []
