"""MKC-57 review round 1 (PR #547 comment 7472119206; rulings D-57-18 to D-57-20).

- D-57-18: a law's name is a whole word on both sides of the reference: "§ 3 EEG-Umlage",
  "§ 14a EnWG-Novelle" and "Alt-EEG § 3" stay bare (row 256 (1)).
- D-57-19: every error while fetching or parsing a source names it: any `httpx.HTTPError`
  (a body that will not decode included) and a malformed URL become a `CorpusFetchError`
  with the source id, and `mkc corpus load` prints its "nothing written" line.
- D-57-20: userinfo and a port other than 443 on a listed host are refused, before the first
  request and as a redirect target (as the operator fetcher, decision 78).
"""

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine
from typer.testing import CliRunner

from mkc.rag.sources import CorpusSource, LicenceClass, SourceType
from tests.rag.conftest import FakeEmbedder
from tests.rag.test_corpus_57_load import _rows, _sources, _use

PAGE = (
    b'<html><body><div class="jnnorm"><div class="jnheader"><h3>'
    b'<span class="jnenbez">&#167; 9</span><span class="jnentitel">Vorgaben</span></h3>'
    b'</div><div class="jurAbsatz">(1) Text.</div></div></body></html>'
)
BASE = "https://www.gesetze-im-internet.de/eeg_2014/"


def _source(url: str) -> CorpusSource:
    return CorpusSource(
        id="eeg-test", title="EEG § 99 (synthetisch)", source_type=SourceType.LAW, url=url,
        version="2026", licence=LicenceClass.OFFICIAL,
    )  # fmt: skip


def _fetch(handler: Callable[[httpx.Request], httpx.Response], url: str) -> str:
    from mkc.rag.fetch import http_fetcher

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return http_fetcher(client=client)(_source(url))


def _html(page: bytes = PAGE) -> httpx.Response:
    return httpx.Response(200, content=page, headers={"content-type": "text/html"})


# --- D-57-18: a whole word on both sides --------------------------------------------------


@pytest.mark.parametrize(
    "query",
    ["§ 3 EEG-Umlage", "§ 14a EnWG-Novelle", "Alt-EEG § 3", "MsbG-Novelle § 3", "§ 3 MsbG_neu"],
)
def test_a_law_name_in_a_compound_is_no_law(query: str) -> None:
    from mkc.rag.retriever import paragraph_refs

    assert [r.law for r in paragraph_refs(query)] == [None], query


@pytest.mark.parametrize(
    ("query", "law"),
    [
        ("§ 3 EEG.", "EEG"),
        ("§ 3 EEG, und", "EEG"),
        ("(§ 14a EnWG)", "EnWG"),
        ("§ 3 MsbG?", "MsbG"),
        ("nach EEG § 9", "EEG"),
    ],
)
def test_a_law_name_before_punctuation_still_scopes(query: str, law: str) -> None:
    from mkc.rag.retriever import paragraph_refs

    assert [r.law for r in paragraph_refs(query)] == [law], query


# --- D-57-19: every fetch error names the source ------------------------------------------


def test_a_body_that_will_not_decode_names_the_source() -> None:
    from mkc.rag.fetch import CorpusFetchError

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=b"not gzip at all",
            headers={"content-type": "text/html", "content-encoding": "gzip"},
        )  # fmt: skip

    with pytest.raises(CorpusFetchError, match="eeg-test") as error:
        _fetch(handler, BASE + "__9.html")
    assert "DecodingError" in str(error.value)


def test_any_http_error_names_the_source() -> None:
    from mkc.rag.fetch import CorpusFetchError

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TooManyRedirects("loop", request=request)

    with pytest.raises(CorpusFetchError, match="eeg-test"):
        _fetch(handler, BASE + "__9.html")


@pytest.mark.parametrize(
    "url",
    ["https://[x/a.html", "https://www.gesetze-im-internet.de:99999/eeg_2014/__9.html"],
    ids=["bad-ipv6", "bad-port"],
)
def test_a_malformed_url_names_the_source_and_sends_nothing(url: str) -> None:
    from mkc.rag.fetch import CorpusFetchError

    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return _html()

    with pytest.raises(CorpusFetchError, match="eeg-test"):
        _fetch(handler, url)
    assert sent == []


def test_corpus_load_reports_a_decoding_error_with_nothing_written(
    corpus_engine: Engine, tmp_path: Path, embedder: FakeEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.cli import app

    def broken(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=b"not gzip", headers={"content-type": "text/html",
                                               "content-encoding": "gzip"},
        )  # fmt: skip

    _use(monkeypatch, embedder, broken)
    result = CliRunner().invoke(app, ["corpus", "load", "--sources", str(_sources(tmp_path))])
    assert result.exit_code == 1, result.output
    assert "nothing written" in result.output and "eeg-10a" in result.output, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert _rows(corpus_engine) == {}


# --- D-57-20: no userinfo, no other port ---------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "https://user:pw@www.gesetze-im-internet.de/eeg_2014/__9.html",
        "https://user@www.gesetze-im-internet.de/eeg_2014/__9.html",
        "https://www.gesetze-im-internet.de:8443/eeg_2014/__9.html",
        "https://www.gesetze-im-internet.de:80/eeg_2014/__9.html",
    ],
    ids=["user-and-password", "user", "port-8443", "port-80"],
)
def test_userinfo_or_another_port_is_refused_before_any_request(url: str) -> None:
    from mkc.rag.fetch import CorpusFetchError

    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return _html()

    with pytest.raises(CorpusFetchError, match="eeg-test"):
        _fetch(handler, url)
    assert sent == []


def test_the_default_port_stated_is_fetched() -> None:
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return _html()

    url = "https://www.gesetze-im-internet.de:443/eeg_2014/__9.html"
    assert _fetch(handler, url).startswith("§ 9 Vorgaben")
    assert len(sent) == 1


@pytest.mark.parametrize(
    "target",
    [
        "https://user:pw@www.gesetze-im-internet.de/eeg_2014/__9b.html",
        "https://www.gesetze-im-internet.de:8443/eeg_2014/__9b.html",
    ],
    ids=["userinfo", "port"],
)
def test_a_redirect_to_userinfo_or_another_port_is_refused(target: str) -> None:
    from mkc.rag.fetch import CorpusFetchError

    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return httpx.Response(302, headers={"location": target})

    with pytest.raises(CorpusFetchError, match="eeg-test"):
        _fetch(handler, BASE + "__9.html")
    assert sent == [BASE + "__9.html"], "the redirect target is never requested"
