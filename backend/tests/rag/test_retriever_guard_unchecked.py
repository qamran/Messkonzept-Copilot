"""MKC-51 (MKC-47 review N3): a guard that raises does not fail the retrieval.

`retrieve(..., guard=...)` screens each returned chunk. When the guard raises for a chunk (a
decision provider outage), the retrieval still returns every chunk, in the same order, and
that chunk's `flagged` is `None`: "not checked", never `False` (clean). The other chunks
keep their verdicts. The three MKC-47 tests in `test_retriever_guard.py` stay as they are.
"""

from typing import Any

from sqlalchemy.orm import Session

from tests.rag.test_retriever import (  # noqa: F401 (pytest fixtures)
    ScriptedEmbedder,
    corpus,
    dim,
    session,
)
from tests.rag.test_retriever_guard import MARKER


def _retrieve(db: Session, size: int, **kwargs: Any) -> list[Any]:
    from mkc.rag.retriever import retrieve

    return retrieve("§ 14a", 3, session=db, embedder=ScriptedEmbedder(size), **kwargs)


def test_a_raising_guard_leaves_its_chunks_not_checked(
    corpus: dict[str, int],  # noqa: F811
    session: Session,  # noqa: F811
    dim: int,  # noqa: F811
) -> None:
    from mkc.models.types import TransientModelError

    plain = _retrieve(session, dim)

    def guard(text: str) -> bool:
        if MARKER in text:
            raise TransientModelError("decision provider down")
        return False

    found = _retrieve(session, dim, guard=guard)

    assert [c.chunk_id for c in found] == [c.chunk_id for c in plain], "same chunks, same order"
    verdicts = {c.source_ref: c.flagged for c in found}
    assert verdicts == {"§ 14a Abs. 1": None, "§ 14a Abs. 2": None, "§ 2 Abs. 3": False}


def test_a_guard_that_always_raises_still_returns_the_chunks(
    corpus: dict[str, int],  # noqa: F811
    session: Session,  # noqa: F811
    dim: int,  # noqa: F811
) -> None:
    from mkc.models.types import TransientModelError

    def guard(_text: str) -> bool:
        raise TransientModelError("decision provider down")

    found = _retrieve(session, dim, guard=guard)

    assert len(found) == 3
    assert all(c.flagged is None for c in found)
