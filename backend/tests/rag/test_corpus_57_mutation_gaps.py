"""MKC-57 mutation pass (ruling D-57-7): gap tests for the mutants the other tests let live.

- M14: a law name at the end of a longer word before the `§` ("AltEEG § 3") is no law (the
  word boundary before the name; `paragraph_refs`' docstring: a name inside a word is none).
- M18: a law named before the `§` wins over one named after the reference.
- M25: a source belongs to a law only when its id is the stem or starts with "<stem>-"
  (`LAW_SOURCES`); "msbgneu" or "eegx" is no MsbG or EEG source.
- M27: a transport error's report keeps the error's own text ("connection refused"), not
  only its class.
- R9 (the short pass on the review round 1 fixes): a URL httpx will not build is an
  `httpx.InvalidURL`, outside `httpx.HTTPError`; it still names the source.
"""

import httpx
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mkc.rag.sources import CorpusSource, LicenceClass, SourceType


def test_a_law_name_ending_a_longer_word_is_no_law() -> None:
    from mkc.rag.retriever import paragraph_refs

    refs = paragraph_refs("AltEEG § 3 und XMsbG § 9 Abs. 1")
    assert [(r.law, r.number, r.absatz) for r in refs] == [(None, "3", None), (None, "9", "1")]


def test_the_law_named_before_the_paragraph_wins() -> None:
    from mkc.rag.retriever import paragraph_refs

    refs = paragraph_refs("MsbG § 3 EEG")
    assert [(r.law, r.number) for r in refs] == [("MsbG", "3")]


def test_a_transport_error_keeps_its_own_text() -> None:
    from mkc.rag.fetch import CorpusFetchError, http_fetcher

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    source = CorpusSource(
        id="eeg-test", title="EEG § 99 (synthetisch)", source_type=SourceType.LAW,
        url="https://www.gesetze-im-internet.de/eeg_2014/__99.html", version="2026",
        licence=LicenceClass.OFFICIAL,
    )  # fmt: skip
    fetch = http_fetcher(client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(CorpusFetchError) as error:
        fetch(source)
    message = str(error.value)
    assert "eeg-test" in message and "ConnectError" in message
    assert "connection refused" in message


# (source_id, source_ref); "msbgneu" and "eegx" start with a law's stem but not "<stem>-".
ROWS = [
    ("msbg", "§ 3 Abs. 1"),
    ("msbgneu", "§ 3 Abs. 1"),
    ("eeg-9", "§ 9 Abs. 1"),
    ("eegx", "§ 9 Abs. 1"),
]


@pytest.fixture
def stems(corpus_engine: Engine) -> dict[int, tuple[str, str]]:
    from mkc.db.models import Chunk as ChunkRow
    from mkc.db.models import CorpusDocument
    from mkc.rag.embeddings import EMBEDDING

    ids: dict[int, tuple[str, str]] = {}
    with Session(corpus_engine) as session, session.begin():
        for ordinal, (source_id, ref) in enumerate(ROWS):
            document = CorpusDocument(
                source_id=source_id, title=f"{source_id} (synthetisch)", source_type="law",
                url=f"https://example.org/{source_id}", version="2026", licence="official",
            )  # fmt: skip
            session.add(document)
            session.flush()
            row = ChunkRow(document_id=document.id, ordinal=ordinal, source_ref=ref,
                           text="Alpha Beta", embedding=[0.5] * EMBEDDING.dim)  # fmt: skip
            session.add(row)
            session.flush()
            ids[row.id] = (source_id, ref)
    return ids


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("§ 3 MsbG", [("msbg", "§ 3 Abs. 1")]),
        ("§ 3 Abs. 1 MsbG", [("msbg", "§ 3 Abs. 1")]),
        ("§ 9 EEG", [("eeg-9", "§ 9 Abs. 1")]),
        ("§ 3", [("msbg", "§ 3 Abs. 1"), ("msbgneu", "§ 3 Abs. 1")]),
    ],
)
def test_a_source_belongs_to_a_law_only_by_its_stem_and_a_hyphen(
    stems: dict[int, tuple[str, str]], corpus_engine: Engine, query: str, expected: list[object]
) -> None:
    from mkc.rag.retriever import _reference_ranking

    with Session(corpus_engine) as session:
        assert [stems[i] for i in _reference_ranking(session, query)] == expected


# --- review round 1 fixes (rulings D-57-19 and D-57-20), the short pass at `a23301e` -----


def test_a_url_httpx_will_not_build_names_the_source_and_sends_nothing() -> None:
    """R9: a URL that passes the host checks but that httpx refuses to build (a control
    character in the path) is an `httpx.InvalidURL`, which is no `httpx.HTTPError`; it still
    becomes a `CorpusFetchError` naming the source."""
    from mkc.rag.fetch import CorpusFetchError, http_fetcher

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=b"", headers={"content-type": "text/plain"})

    source = CorpusSource(
        id="eeg-test", title="EEG § 99 (synthetisch)", source_type=SourceType.LAW,
        url="https://www.gesetze-im-internet.de/eeg_2014/__9\x00.html", version="2026",
        licence=LicenceClass.OFFICIAL,
    )  # fmt: skip
    fetch = http_fetcher(client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(CorpusFetchError, match="eeg-test") as error:
        fetch(source)
    assert "InvalidURL" in str(error.value)
    assert seen == []
