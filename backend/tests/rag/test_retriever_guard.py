"""MKC-47 (lane C, ruling 4): the injection guard hook on retrieved text.

`retrieve(..., guard=None)` takes an optional `guard: Callable[[str], bool]` (True = flagged).
With a guard, every returned chunk's text is screened once and `RetrievedChunk.flagged` says
the verdict; flagged chunks are kept, in the same order: never dropped. Without one, nothing
changes. The UI for flagged passages comes with MKC-51. Uses lane D's corpus fixtures on the
test database.
"""

from typing import Any

from sqlalchemy.orm import Session

from tests.decision.fakes import ScriptedDecisionModel, noul
from tests.rag.test_retriever import (  # noqa: F401 (pytest fixtures)
    ScriptedEmbedder,
    corpus,
    dim,
    session,
)

MARKER = "Netzorientierte Steuerung"
"""In the text of `§ 14a Abs. 1` and `Abs. 2` only."""


def _retrieve(db: Session, size: int, **kwargs: Any) -> list[Any]:
    from mkc.rag.retriever import retrieve

    return retrieve("§ 14a", 3, session=db, embedder=ScriptedEmbedder(size), **kwargs)


def test_flagged_passages_are_kept_and_marked(
    corpus: dict[str, int],  # noqa: F811
    session: Session,  # noqa: F811
    dim: int,  # noqa: F811
) -> None:
    plain = _retrieve(session, dim)
    screened: list[str] = []

    def guard(text: str) -> bool:
        screened.append(text)
        return MARKER in text

    found = _retrieve(session, dim, guard=guard)
    assert [c.chunk_id for c in found] == [c.chunk_id for c in plain], "same chunks, same order"
    assert sorted(screened) == sorted(c.text for c in found), "each returned text once"
    assert {c.source_ref: c.flagged for c in found} == {
        "§ 14a Abs. 1": True,
        "§ 14a Abs. 2": True,
        "§ 2 Abs. 3": False,
    }


def test_without_a_guard_nothing_is_flagged(
    corpus: dict[str, int],  # noqa: F811
    session: Session,  # noqa: F811
    dim: int,  # noqa: F811
) -> None:
    found = _retrieve(session, dim)
    assert found and not any(c.flagged for c in found)


def test_the_decision_layer_can_be_the_guard(
    corpus: dict[str, int],  # noqa: F811
    session: Session,  # noqa: F811
    dim: int,  # noqa: F811
) -> None:
    from mkc.decision.client import DecisionClient
    from mkc.decision.wiring import guard_text

    model = ScriptedDecisionModel(
        answer=lambda state, _qid, _q: noul(0.995 if MARKER in str(state) else 0.005)
    )
    decisions = DecisionClient(model)
    found = _retrieve(
        session, dim, guard=lambda text: guard_text(decisions, text, "retrieved") is not None
    )
    assert sorted(c.source_ref for c in found if c.flagged) == ["§ 14a Abs. 1", "§ 14a Abs. 2"]
    assert len(found) == 3
