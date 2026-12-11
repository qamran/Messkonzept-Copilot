"""MKC-51.1 (decision 128): what makes a retrieved passage relevant.

RRF scores are rank-based (every returned chunk has one), so they cannot say "nothing here
is relevant". `retrieve` therefore gives each chunk two signals the answer side reads:

- `cosine`: the chunk's cosine similarity to the query vector (1 - pgvector's `<=>`);
- `named`: the query names the chunk's paragraph (`§ 14a` names `§ 14a Abs. 1`).

`mkc.rag.answer.is_relevant(chunk, min_cosine)`: named, or a cosine at or above the floor
(`MKC_RAG_MIN_COSINE`, default `DEFAULT_MIN_COSINE`). A shared word alone is not enough: the
keyword side ORs the query's terms, so "gilt" would match most of a law.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session

from tests.rag.test_retriever import (  # noqa: F401 (pytest fixtures)
    ScriptedEmbedder,
    corpus,
    dim,
    session,
)


def _chunk(cosine: float | None, named: bool = False) -> Any:
    from mkc.rag.retriever import RetrievedChunk

    return RetrievedChunk(
        chunk_id=1, score=0.1, source_ref="§ 1 Abs. 1", text="t", cosine=cosine, named=named
    )


def test_the_default_floor_is_set_in_one_place() -> None:
    from mkc.config import Settings
    from mkc.rag.answer import DEFAULT_MIN_COSINE

    assert DEFAULT_MIN_COSINE == 0.4  # MKC-365: the E7 sweep's pick (was 0.5)
    assert Settings().rag_min_cosine == DEFAULT_MIN_COSINE


def test_the_floor_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.config import Settings

    monkeypatch.setenv("MKC_RAG_MIN_COSINE", "0.62")
    assert Settings().rag_min_cosine == 0.62
    monkeypatch.setenv("MKC_RAG_MIN_COSINE", "1.5")
    with pytest.raises(ValueError):
        Settings()


@pytest.mark.parametrize(
    ("cosine", "named", "relevant"),
    [
        (0.5, False, True),  # on the floor
        (0.4999, False, False),  # just under it
        (0.93, False, True),
        (None, False, False),  # no vector: only a named paragraph counts
        (-1.0, True, True),  # named, whatever the cosine
        (None, True, True),
    ],
)
def test_relevant_is_named_or_at_the_floor(
    cosine: float | None, named: bool, relevant: bool
) -> None:
    from mkc.rag.answer import is_relevant

    assert is_relevant(_chunk(cosine, named), 0.5) is relevant


def test_the_floor_is_a_parameter() -> None:
    from mkc.rag.answer import is_relevant

    assert is_relevant(_chunk(0.7), 0.7)
    assert not is_relevant(_chunk(0.7), 0.71)


def test_retrieve_gives_each_chunk_its_cosine_and_whether_it_is_named(
    corpus: dict[str, int],  # noqa: F811
    session: Session,  # noqa: F811
    dim: int,  # noqa: F811
) -> None:
    """ "§ 14a" names both `§ 14a` Absätze (cosine -0.9 and -1.0); `§ 2 Abs. 3` only mentions
    § 14a in its text: a keyword hit, not named, cosine 0.5."""
    from mkc.rag.retriever import retrieve

    found = retrieve("§ 14a", 3, session=session, embedder=ScriptedEmbedder(dim))

    by_ref = {c.source_ref: c for c in found}
    assert set(by_ref) == {"§ 14a Abs. 1", "§ 14a Abs. 2", "§ 2 Abs. 3"}
    assert by_ref["§ 14a Abs. 1"].named and by_ref["§ 14a Abs. 2"].named
    assert not by_ref["§ 2 Abs. 3"].named
    assert by_ref["§ 14a Abs. 1"].cosine == pytest.approx(-1.0, abs=1e-5)
    assert by_ref["§ 14a Abs. 2"].cosine == pytest.approx(-0.9, abs=1e-5)
    assert by_ref["§ 2 Abs. 3"].cosine == pytest.approx(0.5, abs=1e-5)


def test_a_vector_only_hit_is_not_named(
    corpus: dict[str, int],  # noqa: F811
    session: Session,  # noqa: F811
    dim: int,  # noqa: F811
) -> None:
    from mkc.rag.retriever import retrieve

    found = retrieve("Konzessionsabgabe", 2, session=session, embedder=ScriptedEmbedder(dim))

    assert [c.source_ref for c in found] == ["§ 1 Abs. 1", "§ 1 Abs. 2"]
    assert [c.named for c in found] == [False, False]
    assert found[0].cosine == pytest.approx(0.95, abs=1e-5)
