"""MKC-57 (ruling D-57-10): a failed source leaves every other source's earlier copy intact.

One run of `mkc corpus load` is one transaction. In the second full run below, `enwg-14a`
(first in the file) loads a different page and is flushed before `eeg-10a` fails; the
rollback must drop that new copy too, so the database holds the first run's rows exactly.
A test that reloaded the same page could not tell a rollback from a rewrite.
"""

from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine
from typer.testing import CliRunner

from tests.rag.conftest import FakeEmbedder
from tests.rag.test_corpus_57_load import (
    EEG_10A,
    FAILURES,
    LAW_URL,
    OTHER_URL,
    _html,
    _page,
    _rows,
    _sources,
)

runner = CliRunner()

ENWG_14A_FIRST = _page("14a", "Netzorientierte Steuerung", ["(1) Netzbetreiber steuern."])
ENWG_14A_NEW = _page(
    "14a",
    "Netzorientierte Steuerung",
    ["(1) Netzbetreiber steuern neu.", "(2) Ein neuer Absatz."],
)


def _use(
    monkeypatch: pytest.MonkeyPatch,
    embedder: FakeEmbedder,
    pages: dict[str, httpx.Response | None],
    failure: str | None = None,
) -> None:
    from mkc.rag.fetch import http_fetcher

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == LAW_URL and failure is not None:
            return FAILURES[failure](request)
        response = pages[url]
        assert response is not None
        return response

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr("mkc.rag.cli.make_embedder", lambda settings: embedder)
    monkeypatch.setattr("mkc.rag.cli.make_fetcher", lambda settings: http_fetcher(client=client))


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_a_failed_source_keeps_the_other_sources_earlier_copies(
    corpus_engine: Engine,
    tmp_path: Path,
    embedder: FakeEmbedder,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    from mkc.cli import app

    sources = str(_sources(tmp_path))
    _use(monkeypatch, embedder, {OTHER_URL: _html(ENWG_14A_FIRST), LAW_URL: _html(EEG_10A)})
    first = runner.invoke(app, ["corpus", "load", "--sources", sources])
    assert first.exit_code == 0, first.output
    before = _rows(corpus_engine)
    assert before == {
        "enwg-14a": ["§ 14a Abs. 1"],
        "eeg-10a": ["§ 10a Abs. 1", "§ 10a Abs. 2", "§ 10a Abs. 3"],
    }

    _use(monkeypatch, embedder, {OTHER_URL: _html(ENWG_14A_NEW), LAW_URL: None}, failure)
    again = runner.invoke(app, ["corpus", "load", "--sources", sources])
    assert again.exit_code == 1, again.output
    assert "eeg-10a" in again.output and "nothing written" in again.output, again.output
    assert any("Ein neuer Absatz" in t for t in embedder.texts), "enwg-14a loaded first"
    assert _rows(corpus_engine) == before
