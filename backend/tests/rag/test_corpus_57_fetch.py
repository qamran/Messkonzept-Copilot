"""MKC-57 (rulings D-57-3): the EEG sources fetched, chunked and cited, and every failed
fetch or parse reported with the source's id.

Synthetic HTML in the shape of the EEG's single-paragraph pages on gesetze-im-internet.de
(invented text; only the structure follows the real pages): § 9 with lettered Absätze and an
Absatz "(weggefallen)", § 24 with an unnumbered Absatz between (2) and (3), § 3 with one
definitions list and no numbered Absatz. The transport is fake: nothing reaches the network.

Pinned (the test agent's interfaces):
- `http_fetcher()` refuses a source whose host is not on `mkc.rag.sources.ALLOWED_HOSTS`
  with a `CorpusFetchError` before any request is sent.
- Every `CorpusFetchError` of `http_fetcher` names the source's id: an unlisted host, an HTTP
  error, a page with no paragraphs, and a transport error (an `httpx.TransportError` such as a
  refused connection or a timeout, which today escapes as it is).
"""

from collections.abc import Callable

import httpx
import pytest

from mkc.rag.sources import CorpusSource, LicenceClass, SourceType


def _page(heading_number: str, title: str, absaetze: list[str]) -> bytes:
    """One paragraph page: a `jnnorm` with its `jnheader` and one `jurAbsatz` per item."""
    body = "".join(f'<div class="jurAbsatz">{a}</div>' for a in absaetze)
    return f"""<html><head><meta charset="utf-8"/></head><body><div id="paddingLR12">
<div class="jnnorm" title="Einzelnorm"><div class="jnheader"><a name="x"></a>
<a href="index.html">Nichtamtliches Inhaltsverzeichnis</a>
<h3><span class="jnenbez">&#167; {heading_number}</span>&#160;
<span class="jnentitel">{title}</span></h3></div>
<div class="jnhtml"><div>{body}</div>
<div class="jnfussnote">Fu&#223;note: nicht Teil des Textes.</div></div></div>
</div></body></html>""".encode()


EEG_9 = _page(
    "9",
    "Technische Vorgaben",
    [
        "(1) Betreiber von Musteranlagen m&#252;ssen:<dl><dt>1.</dt><dd><div>die Leistung "
        "abrufen lassen,</div></dd><dt>2.</dt><dd><div>die Einspeisung melden.</div></dd></dl>",
        "(2) Bei kleinen Musteranlagen gilt Absatz 1 nur f&#252;r die Nummer 1.",
        "(2a) Steckersolarger&#228;te sind von Absatz 1 ausgenommen.",
        "(6) (weggefallen)",
    ],
)
EEG_24 = _page(
    "24",
    "Zahlungsanspr&#252;che f&#252;r Strom aus mehreren Anlagen",
    [
        "(1) Mehrere Musteranlagen gelten als eine Anlage.",
        "(2) Der Strom wird &#252;ber eine gemeinsame Messeinrichtung abgerechnet.",
        "Zum Zweck der Ermittlung der Anlagengr&#246;&#223;e wird addiert.",
        "(3) Die Zuordnung erfolgt nach &#167; 9 Absatz 1.",
    ],
)
EEG_3 = _page(
    "3",
    "Begriffsbestimmungen",
    [
        "Im Sinn dieses Gesetzes ist oder sind<dl><dt>1.</dt><dd><div>&#8222;Anlage&#8220; "
        "jede Einrichtung zur Erzeugung von Strom,</div></dd><dt>3a.</dt><dd><div>"
        "&#8222;Anlagenbetreiber&#8220; wer die Anlage nutzt,</div></dd><dt>51.</dt><dd><div>"
        "&#8222;Z&#228;hlpunkt&#8220; der Punkt der Messung.</div></dd></dl>"
    ],
)

# id -> (page, expected source_refs in order, heading line every chunk starts with)
CASES = {
    "eeg-9": (
        EEG_9,
        ["§ 9 Abs. 1", "§ 9 Abs. 2", "§ 9 Abs. 2a", "§ 9 Abs. 6"],
        "§ 9 Technische Vorgaben",
    ),
    "eeg-24": (
        EEG_24,
        ["§ 24 Abs. 1", "§ 24 Abs. 2", "§ 24 Abs. 3"],
        "§ 24 Zahlungsansprüche für Strom aus mehreren Anlagen",
    ),
    "eeg-3": (EEG_3, ["§ 3"], "§ 3 Begriffsbestimmungen"),
}


def _committed(source_id: str) -> CorpusSource:
    from mkc.rag.sources import DEFAULT_SOURCES_PATH, load_sources

    by_id = {s.id: s for s in load_sources(DEFAULT_SOURCES_PATH)}
    assert source_id in by_id, f"{source_id} is not in the sources file"
    return by_id[source_id]


def _eeg(source_id: str) -> CorpusSource:
    """The committed source; `eeg-3` is left out of the file (ruling D-57-12), so its page is
    fetched under a source built here with the same id and URL."""
    if source_id == "eeg-3":
        return _source("https://www.gesetze-im-internet.de/eeg_2014/__3.html", "eeg-3")
    return _committed(source_id)


def _fetcher(handler: Callable[[httpx.Request], httpx.Response]) -> Callable[..., str]:
    from mkc.rag.fetch import http_fetcher

    return http_fetcher(client=httpx.Client(transport=httpx.MockTransport(handler)))


def _source(url: str, source_id: str = "eeg-test") -> CorpusSource:
    return CorpusSource(
        id=source_id,
        title="EEG § 99 (synthetisch)",
        source_type=SourceType.LAW,
        url=url,
        version="2026",
        licence=LicenceClass.OFFICIAL,
    )


# --- chunks and citations of the EEG pages ----------------------------------------------


@pytest.mark.parametrize("source_id", sorted(CASES))
def test_an_eeg_page_chunks_per_absatz_with_its_citation(source_id: str) -> None:
    from mkc.rag.chunking import chunk_text
    from mkc.rag.loader import layout_for

    page, refs, heading = CASES[source_id]
    source = _eeg(source_id)
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=page, headers={"content-type": "text/html"})

    text = _fetcher(handler)(source)
    assert seen == [source.url]
    assert "Fußnote" not in text
    chunks = chunk_text(text, source_id=source.id, layout=layout_for(source))
    assert [c.source_ref for c in chunks] == refs
    assert [c.ordinal for c in chunks] == list(range(len(refs)))
    for chunk in chunks:
        assert chunk.source_id == source_id
        assert chunk.text.splitlines()[0] == heading, chunk.text


def test_an_unnumbered_absatz_stays_with_the_absatz_before_it() -> None:
    from mkc.rag.chunking import chunk_text
    from mkc.rag.loader import layout_for

    source = _committed("eeg-24")
    text = _fetcher(
        lambda r: httpx.Response(200, content=EEG_24, headers={"content-type": "text/html"})
    )(source)
    by_ref = {
        c.source_ref: c.text
        for c in chunk_text(text, source_id=source.id, layout=layout_for(source))
    }
    assert "Zum Zweck der Ermittlung der Anlagengröße" in by_ref["§ 24 Abs. 2"]
    assert "Anlagengröße" not in by_ref["§ 24 Abs. 3"]
    # "§ 9 Absatz 1" inside a sentence is no paragraph boundary (decision 81).
    assert by_ref["§ 24 Abs. 3"].endswith("(3) Die Zuordnung erfolgt nach § 9 Absatz 1.")


def test_the_definitions_paragraph_is_one_chunk_with_every_definition() -> None:
    from mkc.rag.chunking import chunk_text
    from mkc.rag.loader import layout_for

    source = _eeg("eeg-3")
    text = _fetcher(
        lambda r: httpx.Response(200, content=EEG_3, headers={"content-type": "text/html"})
    )(source)
    (chunk,) = chunk_text(text, source_id=source.id, layout=layout_for(source))
    for term in ("„Anlage“", "3a. „Anlagenbetreiber“", "51. „Zählpunkt“"):
        assert term in chunk.text, term


# --- a failed fetch or parse is reported with the source's id ----------------------------


def test_a_host_off_the_allow_list_is_refused_before_any_request() -> None:
    from mkc.rag.fetch import CorpusFetchError

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=EEG_9, headers={"content-type": "text/html"})

    with pytest.raises(CorpusFetchError, match="eeg-offlist"):
        _fetcher(handler)(_source("https://evil.example/eeg/__9.html", "eeg-offlist"))
    assert seen == []


def test_an_allow_listed_host_is_fetched() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=EEG_9, headers={"content-type": "text/html"})

    url = "https://www.gesetze-im-internet.de/eeg_2014/__9.html"
    assert _fetcher(handler)(_source(url)).startswith("§ 9 Technische Vorgaben\n")
    assert seen == [url]


def test_an_http_error_names_the_source() -> None:
    from mkc.rag.fetch import CorpusFetchError

    url = "https://www.gesetze-im-internet.de/eeg_2014/__99.html"
    with pytest.raises(CorpusFetchError, match="eeg-test") as error:
        _fetcher(lambda r: httpx.Response(404))(_source(url))
    assert "404" in str(error.value)


def test_a_page_without_paragraphs_names_the_source() -> None:
    from mkc.rag.fetch import CorpusFetchError

    page = b"<html><body><p>Wartungsarbeiten. Bitte sp\xc3\xa4ter.</p></body></html>"
    url = "https://www.gesetze-im-internet.de/eeg_2014/__9.html"
    with pytest.raises(CorpusFetchError, match="eeg-test"):
        _fetcher(
            lambda r: httpx.Response(200, content=page, headers={"content-type": "text/html"})
        )(_source(url))


@pytest.mark.parametrize(
    "error",
    [httpx.ConnectError("connection refused"), httpx.ReadTimeout("read timed out")],
    ids=["connect", "timeout"],
)
def test_a_transport_error_is_a_fetch_error_naming_the_source(error: Exception) -> None:
    from mkc.rag.fetch import CorpusFetchError

    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    url = "https://www.gesetze-im-internet.de/eeg_2014/__9.html"
    with pytest.raises(CorpusFetchError, match="eeg-test"):
        _fetcher(handler)(_source(url))
