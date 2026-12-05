"""MKC-394 item 3, answer 13: the definitions list ranks below a specific passage for a
realistic concept query.

The corpus of `test_legal_definitions_rank.py` (MsbG § 2 as a definitions list, closer to the
query vector and inserted first; § 9 Abs. 1 on Stromspeicher), but the query is the real one:
`find_legal_reasons` builds it with `legal_query` from a PV-with-battery site and the
recommended concept 4 ("PV mit Speicher am gemeinsamen Wechselrichter"), handed over by its
record key. That query names none of § 2's defined terms, so § 9 Abs. 1 comes first.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.scenarios import C4, OPERATOR, facts, pv
from tests.rag.test_legal_definitions_rank import ROWS
from tests.rag.test_retriever import ScriptedEmbedder, _insert
from tests.rag.why_fixtures import WhyApp, build_app

PV_BATTERY = facts(pv=pv(), battery={"present": True, "inverter": "shared"})
"""Scenario `pv-battery-shared-inverter`: concept 4."""


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    for state in build_app(database_env, monkeypatch, dim):
        with state.engine.begin() as conn:
            conn.execute(text("truncate chunk, corpus_document restart identity cascade"))
        with Session(state.engine) as session, session.begin():
            state.ids = _insert(session, "msbg", "law", ROWS, 20, dim)
        yield state


def test_a_pv_battery_concept_query_ranks_the_specific_passage_first(app: WhyApp) -> None:
    from mkc.rag.answer import find_legal_reasons

    embedder = ScriptedEmbedder(app.dim)
    with Session(app.engine) as session:
        reasons = find_legal_reasons(
            session,
            PV_BATTERY,
            embedder=embedder,
            decisions=None,
            min_cosine=0.5,
            record_keys=[f"{OPERATOR}:4"],
        )

    (query,) = embedder.queries
    assert C4.body.title in query, query
    assert reasons.status == "found", reasons
    refs = [p.source_ref for p in reasons.passages]
    assert refs == ["§ 9 Abs. 1", "§ 2"], refs
