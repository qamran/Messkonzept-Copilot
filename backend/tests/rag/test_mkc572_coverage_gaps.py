"""MKC-572.5: coverage gap tests for the legal-reasons search, excerpts, fetcher, chunker and
corpus embedder.

- `find_legal_reasons` without an embedder is `unavailable` and touches nothing.
- `_DaemonPool`: a search cancelled before its thread runs is never run (a fake thread is
  started by hand: no timing).
- `excerpt`: a `?` or `!` ends a sentence; a window over one long sentence whose rest fits
  starts with an ellipsis and keeps the sentence's end.
- `fetch`: a stray or void end tag on a law page changes no text; a body that does not decode
  and a redirect loop are `CorpusFetchError`s naming the source (the loop after exactly
  `MAX_REDIRECTS + 1` requests).
- `chunking`: blank lines before the first `sections` heading make no `Vorspann` block.
- `ProviderEmbedder.from_settings` builds the corpus model's client.

No model, embedding, database or network call.
"""

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from mkc.rag.sources import CorpusSource, LicenceClass, SourceType


class _Untouched:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"{name} used without an embedder")


# --- answer ----------------------------------------------------------------------------------


def test_legal_reasons_without_an_embedder_are_unavailable() -> None:
    from mkc.rag.answer import find_legal_reasons

    reasons = find_legal_reasons(
        _Untouched(),  # type: ignore[arg-type]
        _Untouched(),  # type: ignore[arg-type]
        embedder=None,
        decisions=None,
    )

    assert reasons.status == "unavailable"
    assert reasons.passages == []


def test_a_search_cancelled_before_its_thread_runs_is_never_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mkc.rag import answer

    started: list[Callable[[], None]] = []

    class HeldThread:
        def __init__(self, *, target: Callable[[], None], name: str, daemon: bool) -> None:
            assert daemon, "a search thread must not hold the interpreter's exit"
            self.target = target

        def start(self) -> None:
            started.append(self.target)

    monkeypatch.setattr(answer.threading, "Thread", HeldThread)
    ran: list[str] = []

    future = answer._DaemonPool("test").submit(lambda: ran.append("search"))
    assert future.cancel()
    (run,) = started
    run()

    assert ran == []
    assert future.cancelled()


# --- excerpt ---------------------------------------------------------------------------------


def test_a_question_or_exclamation_mark_ends_a_sentence() -> None:
    from mkc.rag.excerpt import sentences

    assert sentences("Wer misst den Strom? Der Messstellenbetreiber! Das gilt.") == [
        "Wer misst den Strom?",
        "Der Messstellenbetreiber!",
        "Das gilt.",
    ]


def test_a_window_whose_rest_fits_keeps_the_sentence_end() -> None:
    from mkc.rag.excerpt import ELLIPSIS, LEAD, excerpt

    lead = "wort " * 30
    tail = "Messstellenbetreiber baut ein."
    text = lead + tail
    limit = 120
    assert len(text) > limit and len(lead) > LEAD

    found = excerpt(text, "Messstellenbetreiber", limit=limit)

    assert found == f"{ELLIPSIS} " + "wort " * 15 + tail
    assert len(found) <= limit


# --- fetch -----------------------------------------------------------------------------------

LAW_URL = "https://www.gesetze-im-internet.de/eeg_2014/__99.html"


def _source(url: str = LAW_URL) -> CorpusSource:
    return CorpusSource(
        id="eeg-test",
        title="EEG § 99 (synthetisch)",
        source_type=SourceType.LAW,
        url=url,
        version="2026",
        licence=LicenceClass.OFFICIAL,
    )


def _law_page(absatz: str, before: str = "") -> str:
    return (
        f"<html><body>{before}<div class='jnheader'><h3><span class='jnenbez'>§ 99</span>"
        f"<span class='jnentitel'>Messung</span></h3></div>"
        f"<div class='jurAbsatz'>{absatz}</div></body></html>"
    )


def test_stray_and_void_end_tags_change_no_text() -> None:
    from mkc.rag.fetch import law_text

    plain = law_text(_law_page("(1) Der Zähler misst den Bezug."))
    messy = law_text(_law_page("(1) Der Zähler<br></br> misst den Bezug.", before="</div></p>"))

    assert plain == "§ 99 Messung\n(1) Der Zähler misst den Bezug.\n"
    assert messy == plain


def _fetcher(handler: Callable[[httpx.Request], httpx.Response]) -> Callable[..., str]:
    from mkc.rag.fetch import http_fetcher

    return http_fetcher(client=httpx.Client(transport=httpx.MockTransport(handler)))


@pytest.mark.parametrize(
    ("content_type", "body", "encoding"),
    [
        ("text/plain; charset=no-such-codec", b"Text", "no-such-codec"),
        ("text/plain; charset=utf-8", b"Z\xe4hler", "utf-8"),
    ],
)
def test_a_body_that_does_not_decode_is_a_fetch_error(
    content_type: str, body: bytes, encoding: str
) -> None:
    from mkc.rag.fetch import CorpusFetchError

    fetch = _fetcher(
        lambda request: httpx.Response(200, headers={"content-type": content_type}, content=body)
    )
    with pytest.raises(CorpusFetchError, match=f"^eeg-test: cannot decode the page as {encoding}"):
        fetch(_source())


def test_a_redirect_loop_stops_after_the_redirect_limit() -> None:
    from mkc.rag.fetch import MAX_REDIRECTS, CorpusFetchError

    sent: list[str] = []

    def loop(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return httpx.Response(302, headers={"location": f"/eeg_2014/__{len(sent)}.html"})

    with pytest.raises(
        CorpusFetchError, match=rf"^eeg-test: more than {MAX_REDIRECTS} redirects: "
    ):
        _fetcher(loop)(_source())
    assert len(sent) == MAX_REDIRECTS + 1


# --- chunking --------------------------------------------------------------------------------


def test_blank_lines_before_the_first_section_make_no_preamble() -> None:
    from mkc.rag.chunking import PREAMBLE_REF, _section_blocks

    blocks = _section_blocks(["", "", "1. Zweck", "Text."])
    assert [b.ref for b in blocks] == ["Abschnitt 1"]

    with_preamble = _section_blocks(["", "Vorwort.", "1. Zweck"])
    assert [(b.ref, b.lines) for b in with_preamble] == [
        (PREAMBLE_REF, ["Vorwort."]),
        ("Abschnitt 1", []),
    ]


# --- embeddings ------------------------------------------------------------------------------


def test_the_corpus_embedder_is_built_for_the_corpus_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mkc.models import client as models_client
    from mkc.rag.embeddings import EMBEDDING, ProviderEmbedder

    built: list[dict[str, Any]] = []

    def from_settings(settings: Any, **kwargs: Any) -> Any:
        built.append(kwargs)
        return SimpleNamespace(**kwargs)

    monkeypatch.setattr(models_client.EmbeddingClient, "from_settings", from_settings)

    embedder = ProviderEmbedder.from_settings(object())  # type: ignore[arg-type]

    assert built == [
        {"provider": EMBEDDING.provider, "model": EMBEDDING.model, "dim": EMBEDDING.dim}
    ]
    assert embedder.dim == EMBEDDING.dim
    assert embedder.client.model == EMBEDDING.model  # type: ignore[attr-defined]
