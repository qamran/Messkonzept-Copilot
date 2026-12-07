"""MKC-57 (ruling D-57-11): a law named with the paragraph scopes the reference side.

With EEG paragraphs in the corpus, "§ 3" is ambiguous (EEG § 3, MsbG § 3). When a query
names the law with the paragraph ("§ 3 EEG", "§ 14a EnWG", "MsbG § 3"), the reference side
matches only that law's sources; a bare "§ 3" matches every law's § 3, as before
(`test_reference_side.py` stays unchanged).

Pinned (the development agent's interfaces):
- `mkc.rag.retriever.LAW_SOURCES`: law name -> the source-id stem of its sources (a source
  belongs to a law when its id is the stem or starts with "<stem>-"). Every `law` source of
  the committed file belongs to exactly one, and its title names that law.
- `mkc.rag.retriever.paragraph_refs(query)`: the references a query names, each with its law
  (the name as in `LAW_SOURCES`, or None).

The chunk texts hold no digits and none of the query words, so the keyword side finds
nothing; `named` marks the reference side's chunks.
"""

from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from tests.rag.test_retriever import ScriptedEmbedder, _vector

# (source_id, url, source_ref); inserted in this order, so the chunk ids rise down the list.
LAW = "https://www.gesetze-im-internet.de/"
ROWS = [
    ("msbg", LAW + "messbg/BJNR203410016.html", "§ 3 Abs. 1"),
    ("msbg", LAW + "messbg/BJNR203410016.html", "§ 3 Abs. 2"),
    ("eeg-3", LAW + "eeg_2014/__3.html", "§ 3"),
    ("eeg-9", LAW + "eeg_2014/__9.html", "§ 9 Abs. 1"),
    ("eeg-9", LAW + "eeg_2014/__9.html", "§ 9 Abs. 2"),
    ("enwg-14a", LAW + "enwg_2005/__14a.html", "§ 14a Abs. 1"),
    ("enwg-14a", LAW + "enwg_2005/__14a.html", "§ 14a Abs. 2"),
    ("refg", "https://example.org/refg", "§ 3"),
    ("refg", "https://example.org/refg", "§ 14a Abs. 1"),
    ("refg", "https://example.org/refg", "§ 10a Abs. 1"),
    ("refg", "https://example.org/refg", "§ 9 Abs. 2"),
]
MSBG_3 = {("msbg", "§ 3 Abs. 1"), ("msbg", "§ 3 Abs. 2")}
EEG_3 = {("eeg-3", "§ 3")}
EEG_9 = {("eeg-9", "§ 9 Abs. 1"), ("eeg-9", "§ 9 Abs. 2")}
ENWG_14A = {("enwg-14a", "§ 14a Abs. 1"), ("enwg-14a", "§ 14a Abs. 2")}
REFG_3 = {("refg", "§ 3")}
REFG_14A = {("refg", "§ 14a Abs. 1")}


@pytest.fixture
def laws(corpus_engine: Engine) -> dict[int, tuple[str, str]]:
    """The chunks of three laws and a synthetic one; chunk id -> (source_id, source_ref)."""
    from mkc.db.models import Chunk as ChunkRow
    from mkc.db.models import CorpusDocument
    from mkc.rag.embeddings import EMBEDDING

    ids: dict[int, tuple[str, str]] = {}
    documents: dict[str, CorpusDocument] = {}
    with Session(corpus_engine) as session, session.begin():
        for ordinal, (source_id, url, ref) in enumerate(ROWS):
            if source_id not in documents:
                documents[source_id] = CorpusDocument(
                    source_id=source_id, title=f"{source_id} (synthetisch)", source_type="law",
                    url=url, version="2026", licence="official",
                )  # fmt: skip
                session.add(documents[source_id])
                session.flush()
            vector = _vector(0.5, 2 + ordinal, EMBEDDING.dim)
            row = ChunkRow(document_id=documents[source_id].id, ordinal=ordinal, source_ref=ref,
                           text="Alpha Beta", embedding=vector)  # fmt: skip
            session.add(row)
            session.flush()
            ids[row.id] = (source_id, ref)
    return ids


def _named(engine: Engine, ids: dict[int, tuple[str, str]], query: str) -> list[Any]:
    """The chunks the reference side found, in the retriever's order (k = all chunks)."""
    from mkc.rag.embeddings import EMBEDDING
    from mkc.rag.retriever import retrieve

    seen: list[Any] = []
    with Session(engine) as session:
        embedder = ScriptedEmbedder(EMBEDDING.dim)
        found = retrieve(query, len(ROWS), session=session, embedder=embedder,
                         tracers=[seen.append])  # fmt: skip
    assert seen[0].keyword_hits == 0, "the texts share no term with the query"
    named = [ids[c.chunk_id] for c in found if c.named]
    assert seen[0].reference_hits == len(named)
    return named


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("§ 3", MSBG_3 | EEG_3 | REFG_3),  # bare: every law's § 3, as before
        ("§ 3 EEG", EEG_3),
        ("Was gilt nach § 3 EEG?", EEG_3),
        ("§ 3 eeg", EEG_3),
        ("MsbG § 3", MSBG_3),
        ("Was regelt MsbG § 3?", MSBG_3),
        ("§ 3 MsbG", MSBG_3),
        ("§ 14a EnWG", ENWG_14A),
        ("EnWG § 14a", ENWG_14A),
        ("§ 14a", ENWG_14A | REFG_14A),
        ("§ 9 Abs. 2 Satz 1 Nr. 3 EEG", EEG_9),
        ("§ 3 EEG und § 14a", EEG_3 | ENWG_14A | REFG_14A),
        ("§ 3 EEG und § 3", MSBG_3 | EEG_3 | REFG_3),  # a chunk found twice appears once
        ("§ 3 EnWG", set()),  # no EnWG § 3 in the corpus: not MsbG's or EEG's
        ("§ 10a EEG", set()),  # the synthetic law's § 10a is no EEG paragraph
        ("§ 10a", {("refg", "§ 10a Abs. 1")}),
    ],
)
def test_a_named_law_scopes_the_reference_side(
    laws: dict[int, tuple[str, str]], corpus_engine: Engine, query: str, expected: set[Any]
) -> None:
    named = _named(corpus_engine, laws, query)
    assert len(named) == len(set(named)), named
    assert set(named) == expected


def _ranking(engine: Engine, ids: dict[int, tuple[str, str]], query: str) -> list[Any]:
    """The reference side's own order (the fused order can tie it away)."""
    from mkc.rag.retriever import _reference_ranking

    with Session(engine) as session:
        return [ids[i] for i in _reference_ranking(session, query)]


@pytest.mark.parametrize("query", ["§ 3 Abs. 2 MsbG", "MsbG § 3 Absatz 2"])
def test_the_named_absatz_comes_first_within_the_law(
    laws: dict[int, tuple[str, str]], corpus_engine: Engine, query: str
) -> None:
    assert _ranking(corpus_engine, laws, query) == [("msbg", "§ 3 Abs. 2"), ("msbg", "§ 3 Abs. 1")]


def test_the_same_absatz_of_another_law_is_not_named(
    laws: dict[int, tuple[str, str]], corpus_engine: Engine
) -> None:
    """ "§ 9 Abs. 2 EEG" names EEG's Absatz only: the synthetic law's "§ 9 Abs. 2", found by
    the bare "§ 9", is not lifted ahead of EEG's § 9 Abs. 1."""
    assert _ranking(corpus_engine, laws, "§ 9 Abs. 2 EEG und § 9") == [
        ("eeg-9", "§ 9 Abs. 2"),
        ("eeg-9", "§ 9 Abs. 1"),
        ("refg", "§ 9 Abs. 2"),
    ]


# --- the parsed references -------------------------------------------------------------


def test_paragraph_refs_names_the_law_of_each_reference() -> None:
    from mkc.rag.retriever import paragraph_refs

    refs = paragraph_refs("MsbG § 3 und § 14a Abs. 1 EnWG und § 9")
    assert [(r.law, r.number, r.absatz) for r in refs] == [
        ("MsbG", "3", None),
        ("EnWG", "14a", "1"),
        (None, "9", None),
    ]


def test_a_law_inside_a_word_is_no_law() -> None:
    from mkc.rag.retriever import paragraph_refs

    assert [r.law for r in paragraph_refs("EEG-Umlage § 3, § 3 EEGs")] == [None, None]


def test_every_law_source_of_the_file_belongs_to_one_law() -> None:
    from mkc.rag.retriever import LAW_SOURCES
    from mkc.rag.sources import DEFAULT_SOURCES_PATH, SourceType, load_sources

    for source in load_sources(DEFAULT_SOURCES_PATH):
        if source.source_type is not SourceType.LAW:
            continue
        laws = [
            law
            for law, stem in LAW_SOURCES.items()
            if source.id == stem or source.id.startswith(stem + "-")
        ]
        assert len(laws) == 1, (source.id, laws)
        assert laws[0] in source.title, (source.id, source.title)


# --- the legal-reasons query never scopes its § 14a part by a concept's title ----------------


def test_a_concept_title_ending_in_a_law_does_not_scope_the_14a_part() -> None:
    """Guard: `legal_query` puts the meter purposes (a record has at least one meter) between
    the titles and the facts, so a title ending in a law's name never stands right before
    the `§ 14a` part (decision 192's order)."""
    from mkc.rag.answer import legal_query
    from mkc.rag.retriever import paragraph_refs
    from tests.advisor.scenarios import VERBRAUCH, Z1_BEZUG, concept, facts

    site = facts(sve=[{"type": "heat_pump", "modul14a": 2}, {"type": "wallbox", "modul14a": 1}])
    for law in ("EEG", "MsbG", "EnWG"):
        record = concept(310, "9", f"Überschusseinspeisung nach {law}", [Z1_BEZUG], [],
                         [(VERBRAUCH, "stated")])  # fmt: skip
        query = legal_query(site, concept=[record, record])
        assert query.count("§ 14a") == 2, query
        assert [r.law for r in paragraph_refs(query)] == [None, None], query
