"""MKC-394 item 3: a pure definitions list ranks below a specific passage.

Pinned (coordinator ruling 3):

- `find_legal_reasons` returns its passages best first. A chunk that is a pure definitions
  list (MsbG § 2: the reference `§ 2`, the heading "Begriffsbestimmungen", "Im Sinne dieses
  Gesetzes ...", then numbered terms) comes after a specific relevant chunk, unless the query
  names one of its defined terms (the word that opens a numbered item, e.g. "Zählpunkt").
  How it is detected and where it is ranked down is the development
  agent's choice; the decision says which.
- `find_legal_reasons` builds its query with `mkc.rag.answer.legal_query` (looked up on the
  module at call time), so these tests fix the query text and stay apart from item 2.

The fixture is made so the definitions chunk wins today on every side: it is inserted
first, has the higher cosine, and shares more of the query's words.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from mkc.advisor.facts import Battery, SiteFacts
from tests.rag.test_retriever import ScriptedEmbedder, _insert
from tests.rag.why_fixtures import WhyApp, build_app

DEFINITIONS = (
    "§ 2 Begriffsbestimmungen\nIm Sinne dieses Gesetzes ist oder sind "
    "1. Anschlussbegehrender jede Person, die den Anschluss einer Erzeugungsanlage oder eines "
    "Stromspeichers an das Netz begehrt, "
    "2. Anschlussnehmer jede Person, in deren Auftrag ein Stromspeicher oder eine "
    "Erzeugungsanlage mit Einspeisung an das Netz angeschlossen wird, "
    "3. Anschlussnutzer der zur Nutzung des Netzanschlusses berechtigte Betreiber einer "
    "Erzeugungsanlage oder eines Stromspeichers, "
    "4. Grundzuständiger der Messstellenbetreiber, der den Messstellenbetrieb für Einspeisung "
    "und Bezug wahrnimmt, "
    "5. Wurzelzertifikat das Zertifikat der Stelle, die den Messstellenbetrieb absichert, "
    "6. Zählpunkt der Punkt, an dem die Einspeisung eines Stromspeichers messtechnisch "
    "erfasst wird."
)
SPECIFIC = (
    "§ 9 Messung bei Stromspeichern\n(1) Wird ein Stromspeicher hinter dem Netzanschluss "
    "betrieben, misst der Betreiber der Messstelle seine Einspeisung getrennt."
)
# (source_ref, text, cosine to the query vector): the definitions list first and closer.
ROWS = [("§ 2", DEFINITIONS, 0.97), ("§ 9 Abs. 1", SPECIFIC, 0.80)]

SPECIFIC_QUERY = "Messstellenbetrieb Stromspeicher Erzeugungsanlage Einspeisung"
"""Names no defined term, but shares words with the definitions' bodies."""
TERM_QUERY = "Zählpunkt Stromspeicher Einspeisung"
"""Names the defined term "Zählpunkt"."""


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


def refs_for(app: WhyApp, monkeypatch: pytest.MonkeyPatch, query: str) -> list[str]:
    from mkc.rag.answer import find_legal_reasons

    def fixed(*_args: Any, **_kwargs: Any) -> str:
        return query

    monkeypatch.setattr("mkc.rag.answer.legal_query", fixed)
    site = SiteFacts(operator_id="x", battery=Battery(present=True))
    with Session(app.engine) as session:
        reasons = find_legal_reasons(
            session, site, embedder=ScriptedEmbedder(app.dim), decisions=None, min_cosine=0.5
        )
    assert reasons.status == "found", reasons
    return [p.source_ref for p in reasons.passages]


def test_a_specific_passage_ranks_above_a_definitions_list(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    refs = refs_for(app, monkeypatch, SPECIFIC_QUERY)

    assert refs[0] == "§ 9 Abs. 1", refs


def test_a_definitions_list_stays_when_the_query_names_its_term(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Guard (green today): asked for a defined term, the definitions list keeps its rank."""
    refs = refs_for(app, monkeypatch, TERM_QUERY)

    assert refs[0] == "§ 2", refs
