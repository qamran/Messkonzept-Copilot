"""MKC-57 (ruling D-57-3): a source whose fetch or parse fails is reported and nothing of it
is stored; an EEG source loads with its citations.

`mkc corpus load` runs the real `http_fetcher` over a fake transport (no network) and a fake
embedder (no model). One run is one transaction (the runbook): a failed source leaves the
database as it was, an earlier copy of that source included.

Pinned: the command exits 1, and its output names the failed source's id and says nothing
was written ("nothing written"), for a page with no paragraphs, an HTTP error and a
transport error alike. Today a transport error escapes as a traceback and the other two name
only the URL or nothing.
"""

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine, text
from typer.testing import CliRunner

from tests.rag.conftest import FakeEmbedder

runner = CliRunner()

LAW_URL = "https://www.gesetze-im-internet.de/eeg_2014/__10a.html"
OTHER_URL = "https://www.gesetze-im-internet.de/enwg_2005/__14a.html"

SOURCES_YAML = f"""\
sources:
  - id: enwg-14a
    title: EnWG § 14a (synthetisch)
    source_type: law
    url: {OTHER_URL}
    version: "2026"
    licence: official
  - id: eeg-10a
    title: EEG § 10a (synthetisch)
    source_type: law
    url: {LAW_URL}
    version: "2026"
    licence: official
"""


def _page(number: str, title: str, absaetze: list[str]) -> bytes:
    body = "".join(f'<div class="jurAbsatz">{a}</div>' for a in absaetze)
    return f"""<html><head><meta charset="utf-8"/></head><body>
<div class="jnnorm"><div class="jnheader"><h3><span class="jnenbez">&#167; {number}</span>
<span class="jnentitel">{title}</span></h3></div><div class="jnhtml">{body}</div></div>
</body></html>""".encode()


EEG_10A = _page(
    "10a",
    "Messstellenbetrieb",
    [
        "(1) F&#252;r den Messstellenbetrieb gilt das Mustergesetz.",
        "(2) Der Messstellenbetreiber stattet Musterz&#228;hlpunkte aus.",
        "(3) Musterger&#228;te d&#252;rfen vorher betrieben werden.",
    ],
)
ENWG_14A = _page("14a", "Netzorientierte Steuerung", ["(1) Netzbetreiber steuern."])
NO_PARAGRAPHS = b"<html><body><p>Wartungsarbeiten.</p></body></html>"


def _html(page: bytes) -> httpx.Response:
    return httpx.Response(200, content=page, headers={"content-type": "text/html"})


Handler = Callable[[httpx.Request], httpx.Response]


def _use(monkeypatch: pytest.MonkeyPatch, embedder: FakeEmbedder, eeg: Handler) -> None:
    """The CLI fetches with the real `http_fetcher` over a fake transport."""
    from mkc.rag.fetch import http_fetcher

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == OTHER_URL:
            return _html(ENWG_14A)
        return eeg(request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr("mkc.rag.cli.make_embedder", lambda settings: embedder)
    monkeypatch.setattr("mkc.rag.cli.make_fetcher", lambda settings: http_fetcher(client=client))


def _sources(tmp_path: Path) -> Path:
    path = tmp_path / "corpus_sources.yaml"
    path.write_text(SOURCES_YAML, encoding="utf-8")
    return path


def _rows(engine: Engine) -> dict[str, list[str]]:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "select d.source_id, c.source_ref from chunk c join corpus_document d "
                "on d.id = c.document_id order by d.source_id, c.ordinal"
            )
        ).all()
        documents = conn.execute(text("select source_id from corpus_document")).scalars().all()
    by_source: dict[str, list[str]] = {str(s): [] for s in documents}
    for source_id, ref in rows:
        by_source[str(source_id)].append(str(ref))
    return by_source


def _raise(error: Exception) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    return handler


FAILURES: dict[str, Handler] = {
    "no-paragraphs": lambda r: _html(NO_PARAGRAPHS),
    "http-500": lambda r: httpx.Response(500),
    "connect-error": _raise(httpx.ConnectError("connection refused")),
}


def test_an_eeg_source_loads_with_its_citations(
    corpus_engine: Engine, tmp_path: Path, embedder: FakeEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.cli import app

    _use(monkeypatch, embedder, lambda r: _html(EEG_10A))
    result = runner.invoke(app, ["corpus", "load", "--sources", str(_sources(tmp_path))])
    assert result.exit_code == 0, result.output
    assert "eeg-10a: 3 chunks" in result.output
    assert _rows(corpus_engine)["eeg-10a"] == ["§ 10a Abs. 1", "§ 10a Abs. 2", "§ 10a Abs. 3"]


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_a_failed_source_is_reported_and_nothing_is_written(
    corpus_engine: Engine,
    tmp_path: Path,
    embedder: FakeEmbedder,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    from mkc.cli import app

    _use(monkeypatch, embedder, FAILURES[failure])
    result = runner.invoke(app, ["corpus", "load", "--sources", str(_sources(tmp_path))])
    assert result.exit_code == 1, result.output
    assert "eeg-10a" in result.output, result.output
    assert "nothing written" in result.output, result.output
    assert _rows(corpus_engine) == {}


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_a_failed_reload_keeps_the_earlier_copy(
    corpus_engine: Engine,
    tmp_path: Path,
    embedder: FakeEmbedder,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    from mkc.cli import app

    sources = str(_sources(tmp_path))
    _use(monkeypatch, embedder, lambda r: _html(EEG_10A))
    first = runner.invoke(app, ["corpus", "load", "--sources", sources])
    assert first.exit_code == 0, first.output
    before = _rows(corpus_engine)

    _use(monkeypatch, embedder, FAILURES[failure])
    again = runner.invoke(app, ["corpus", "load", "--sources", sources, "--source", "eeg-10a"])
    assert again.exit_code == 1, again.output
    assert "eeg-10a" in again.output, again.output
    assert _rows(corpus_engine) == before
    assert before["eeg-10a"] == ["§ 10a Abs. 1", "§ 10a Abs. 2", "§ 10a Abs. 3"]
