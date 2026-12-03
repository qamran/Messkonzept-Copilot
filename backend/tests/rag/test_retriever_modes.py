"""MKC-52 (E7, coordinator ruling 2): one retrieval mode at a time in `mkc.rag.retriever`.

E7 compares hybrid retrieval with vector-only and keyword-only retrieval, so `retrieve`
gains a mode switch. Pinned interface:

- `mkc.rag.retriever.MODES == ("hybrid", "vector", "keyword")`.
- `retrieve(query, k, *, session, embedder, ..., mode="hybrid")`: `hybrid` (the default) is
  today's fusion of the keyword, vector and reference sides, unchanged; `vector` ranks by the
  vector side alone (cosine order); `keyword` ranks by the full-text side alone. Neither
  single mode uses the reference side. An unknown mode is a `ValueError` before anything runs
  (no embedding, no trace), like a bad `k`.
- The trace counts only the sides that ran: `vector` has `keyword_hits == 0`, `keyword` has
  `vector_hits == 0`, and both have `reference_hits == 0`.

Left free: whether `keyword` mode embeds the query (for `RetrievedChunk.cosine`). The order
tests use queries without `§`; the trace test pins that no single mode runs the reference
side (a test agent's choice, open to the coordinator).

The corpus is `tests/rag/test_retriever.py`'s (unit vectors with set cosines to the query
vector `e0`); the existing retriever tests guard the default mode.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from tests.rag.test_retriever import DECISION, LAW, VECTOR_ORDER, ScriptedEmbedder, _insert


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def corpus(corpus_engine: Engine, dim: int) -> dict[str, int]:
    with Session(corpus_engine) as session, session.begin():
        ids = _insert(session, "musterg", "law", LAW, 2, dim)
        ids |= _insert(session, "bk6-muster", "bnetza_decision", DECISION, 20, dim)
    return ids


@pytest.fixture
def session(corpus_engine: Engine) -> Iterator[Session]:
    with Session(corpus_engine) as s:
        yield s


def _retrieve(session: Session, query: str, k: int, embedder: Any, **kwargs: Any) -> list[Any]:
    from mkc.rag.retriever import retrieve

    return retrieve(query, k, session=session, embedder=embedder, **kwargs)


def test_the_modes_are_named() -> None:
    from mkc.rag.retriever import MODES

    assert MODES == ("hybrid", "vector", "keyword")


def test_vector_mode_ranks_by_cosine_alone(
    corpus: dict[str, int], session: Session, dim: int
) -> None:
    """ "Zähler" is a keyword of `§ 3`; the vector side alone ignores it."""
    found = _retrieve(session, "Was misst der Zähler?", 5, ScriptedEmbedder(dim), mode="vector")
    assert [c.source_ref for c in found] == VECTOR_ORDER[:5]


def test_keyword_mode_returns_only_full_text_hits(
    corpus: dict[str, int], session: Session, dim: int
) -> None:
    """Only the two `§ 3` chunks hold "Zähler" (in their heading; Abs. 1 twice): keyword
    mode returns them alone, fewer than k, and no vector-only chunk."""
    found = _retrieve(session, "Zähler", 5, ScriptedEmbedder(dim), mode="keyword")
    assert [c.source_ref for c in found] == ["§ 3 Abs. 1", "§ 3 Abs. 2"]


def test_keyword_mode_finds_nothing_without_a_shared_term(
    corpus: dict[str, int], session: Session, dim: int
) -> None:
    assert _retrieve(session, "Fotosynthese", 5, ScriptedEmbedder(dim), mode="keyword") == []


def test_hybrid_is_the_default_and_unchanged(
    corpus: dict[str, int], session: Session, dim: int
) -> None:
    plain = _retrieve(session, "Zähler", 5, ScriptedEmbedder(dim))
    hybrid = _retrieve(session, "Zähler", 5, ScriptedEmbedder(dim), mode="hybrid")
    assert [c.chunk_id for c in plain] == [c.chunk_id for c in hybrid]
    assert len(hybrid) == 5, "the vector side fills the result beyond the keyword hit"
    assert hybrid[0].source_ref == "§ 3 Abs. 1", "both sides rank it: first after fusion"


def test_the_modes_give_different_rankings(
    corpus: dict[str, int], session: Session, dim: int
) -> None:
    query = "Wärmepumpe Steuerung"
    refs = {
        mode: [c.source_ref for c in _retrieve(session, query, 5, ScriptedEmbedder(dim), mode=mode)]
        for mode in ("hybrid", "vector", "keyword")
    }
    assert refs["vector"] == VECTOR_ORDER[:5]
    assert refs["keyword"] and set(refs["keyword"]) <= {
        "§ 2 Abs. 3", "§ 14a Abs. 1", "§ 14a Abs. 2", "Abschnitt 3"
    }  # fmt: skip
    assert refs["hybrid"] != refs["vector"]


@pytest.mark.parametrize("mode", ["bm25", "", "Hybrid"])
def test_an_unknown_mode_is_refused_before_anything_runs(
    corpus: dict[str, int], session: Session, dim: int, mode: str
) -> None:
    embedder = ScriptedEmbedder(dim)
    traces: list[Any] = []
    with pytest.raises(ValueError, match="mode"):
        _retrieve(session, "Zähler", 5, embedder, mode=mode, tracers=[traces.append])
    assert embedder.queries == []
    assert traces == []


@pytest.mark.parametrize(
    ("mode", "zero"),
    [
        ("vector", ("keyword_hits", "reference_hits")),
        ("keyword", ("vector_hits", "reference_hits")),
    ],
)
def test_the_trace_counts_only_the_side_that_ran(
    corpus: dict[str, int], session: Session, dim: int, mode: str, zero: tuple[str, ...]
) -> None:
    traces: list[Any] = []
    query = "Zähler nach § 14a"  # every side would have hits in hybrid mode
    _retrieve(session, query, 5, ScriptedEmbedder(dim), mode=mode, tracers=[traces.append])
    (trace,) = traces
    for name in zero:
        assert getattr(trace, name) == 0, (mode, name, trace)
    other = "vector_hits" if mode == "vector" else "keyword_hits"
    assert getattr(trace, other) > 0


def test_hybrid_trace_still_counts_every_side(
    corpus: dict[str, int], session: Session, dim: int
) -> None:
    traces: list[Any] = []
    _retrieve(session, "Zähler nach § 14a", 5, ScriptedEmbedder(dim), tracers=[traces.append])
    (trace,) = traces
    assert trace.keyword_hits > 0 and trace.vector_hits > 0 and trace.reference_hits > 0
