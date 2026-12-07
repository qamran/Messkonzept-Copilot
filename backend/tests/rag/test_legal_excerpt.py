"""MKC-394 item 1: each passage carries a short excerpt; the full Absatz stays in `quote`.

Pinned (coordinator ruling 4):

- `mkc.rag.excerpt.excerpt(text: str, query: str) -> str`: the sentences of `text` that best
  match `query`'s terms, in text order, at most `mkc.rag.excerpt.MAX_EXCERPT_CHARS` (an int,
  at most 400) characters, cut on sentence boundaries. Non-adjacent sentences may be joined
  with an ellipsis ("…"). Never empty for a non-blank text. A text that fits the bound whole
  is its own excerpt (nothing is hidden, so the page shows no "show all").
- An abbreviation inside a sentence ("Abs.", "Nr.", "z. B.") does not end the sentence.
- One sentence longer than the bound (MsbG § 2 is one sentence of some 30 numbered terms):
  the excerpt still holds the bound, is not empty and keeps the query's term. How it cuts
  inside that sentence is the development agent's choice.
- `QuotedPassage.excerpt: str` beside `quote` (additive): `quote` stays the stored text,
  unchanged; the recommend route's passages carry both.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv
from tests.advisor.test_rules_api import user
from tests.rag.test_retriever import _insert
from tests.rag.test_why_api import assert_quoted_from_corpus
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app

HEADING = "§ 14a Steuerbare Verbrauchseinrichtungen"
SENTENCES = [
    "(2) Betreiber von Elektrizitätsverteilernetzen schließen mit den Lieferanten "
    "Vereinbarungen nach § 14a Abs. 1 über die netzorientierte Steuerung.",
    "Die Vereinbarung gilt für jede Anlage nach Nr. 2 der Anlage, z. B. für eine Wallbox "
    "oder einen Ladepunkt im Haushalt.",
    "Das Entgelt wird für die Dauer der Vereinbarung nach den Vorgaben der "
    "Regulierungsbehörde ermittelt und jährlich angepasst.",
    "Die Betreiber veröffentlichen die Bedingungen auf ihrer Internetseite in einer leicht "
    "zugänglichen und maschinenlesbaren Form.",
    "Die Steuerung darf die Mindestleistung der Anlage nicht unterschreiten und muss "
    "diskriminierungsfrei und nachvollziehbar erfolgen.",
    "Die Einzelheiten der technischen Umsetzung legt die Regulierungsbehörde durch "
    "Festlegung fest.",
    "Für eine Wärmepumpe mit getrennter Messung über einen eigenen Zähler gilt ein "
    "reduziertes Netzentgelt nach Modul 2.",
    "Die Messung erfolgt über ein intelligentes Messsystem des grundzuständigen "
    "Messstellenbetreibers.",
]
LONG = HEADING + "\n" + " ".join(SENTENCES)
"""A long Absatz in the chunk shape of `mkc.rag.chunking`: the heading line, then the Absatz."""

SHORT = (
    "§ 14a Steuerbare Verbrauchseinrichtungen\n(2) Für eine Wärmepumpe nach Modul 2 gilt ein "
    "reduziertes Netzentgelt mit getrennter Messung."
)

DEFINED = [
    f"{n}. Begriff{n} die Bezeichnung einer Einrichtung im Netzgebiet," for n in range(1, 25)
]
DEFINITIONS = (
    "§ 2 Begriffsbestimmungen\nIm Sinne dieses Gesetzes ist oder sind "
    + " ".join(DEFINED)
    + " 25. Zählpunkt der Punkt, an dem der Energiefluss messtechnisch erfasst wird, "
    + " ".join(f"{n}. Begriff{n} die Bezeichnung einer Einrichtung," for n in range(26, 31))
    + " 31. Zählerstand der abgelesene Wert."
)
"""One sentence (MsbG § 2's shape), far longer than the bound; the term asked for sits deep."""


def excerpt_api() -> tuple[Any, int]:
    from mkc.rag.excerpt import MAX_EXCERPT_CHARS, excerpt

    return excerpt, MAX_EXCERPT_CHARS


def whole_sentences(found: str) -> list[str]:
    """The pieces of `LONG` the excerpt is made of, in order; fails if any piece is not a
    whole sentence (or the heading line)."""
    rest = " ".join(found.replace("…", " ").split())
    pieces: list[str] = []
    for piece in [HEADING, *SENTENCES]:
        if rest.startswith(piece):
            pieces.append(piece)
            rest = rest[len(piece) :].lstrip()
    assert rest == "", f"not whole sentences of the text: {found!r}"
    return pieces


def test_the_bound_is_at_most_400_characters() -> None:
    _excerpt, bound = excerpt_api()
    assert isinstance(bound, int)
    assert 0 < bound <= 400


def test_a_long_absatz_gives_the_matching_sentence_within_the_bound() -> None:
    excerpt, bound = excerpt_api()
    assert len(LONG) > 2 * bound, "the fixture is long enough to need an excerpt"

    found = excerpt(LONG, "Wärmepumpe getrennte Messung Modul 2")

    assert 0 < len(found) <= bound, found
    assert SENTENCES[6] in whole_sentences(found), "the sentence that matches the query"


def test_an_abbreviation_does_not_end_a_sentence() -> None:
    excerpt, bound = excerpt_api()

    found = excerpt(LONG, "Wallbox Ladepunkt")

    assert len(found) <= bound
    assert SENTENCES[1] in whole_sentences(found), "'Nr. 2' and 'z. B.' stay inside it"


def test_a_text_that_fits_is_its_own_excerpt() -> None:
    excerpt, bound = excerpt_api()
    assert len(SHORT) <= bound

    assert excerpt(SHORT, "Wärmepumpe Modul 2") == SHORT


def test_no_matching_term_still_gives_whole_sentences_within_the_bound() -> None:
    excerpt, bound = excerpt_api()

    found = excerpt(LONG, "Konzessionsabgabe Gasleitung")

    assert 0 < len(found) <= bound
    assert whole_sentences(found)


def test_one_sentence_longer_than_the_bound_still_holds_it_and_keeps_the_term() -> None:
    excerpt, bound = excerpt_api()
    assert len(DEFINITIONS) > 3 * bound

    found = excerpt(DEFINITIONS, "Was ist ein Zählpunkt?")

    assert 0 < len(found) <= bound, len(found)
    assert "Zählpunkt" in found


# --- the route: each legal-reasons passage carries its excerpt ------------------------------

SITE = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2).model_dump(mode="json")


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    """MKC-572.1 (ruling C-16-13): the searches run under `FOUND_DEADLINE`, not the default
    6 s a busy machine's search may outlast; nothing hangs here, so it is setup, not a bound."""
    from tests.rag.test_legal_reasons_deadline import ENV, FOUND_DEADLINE

    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    yield from build_app(database_env, monkeypatch, dim)


def passages(app: WhyApp) -> list[dict[str, Any]]:
    response = app.client.post(RECOMMEND, json=SITE, headers=user())
    assert response.status_code == 200, response.text
    reasons = response.json()["legal_reasons"]
    assert reasons["status"] == "found", reasons
    found: list[dict[str, Any]] = reasons["passages"]
    return found


def test_each_passage_carries_an_excerpt_beside_the_full_quote(app: WhyApp) -> None:
    found = passages(app)

    assert_quoted_from_corpus(app, found)  # `quote` is still the stored text
    for passage in found:
        assert isinstance(passage.get("excerpt"), str), passage
    _excerpt, bound = excerpt_api()
    for passage in found:
        assert 0 < len(passage["excerpt"]) <= bound


def test_a_long_absatz_is_shown_as_an_excerpt_and_quoted_whole(app: WhyApp) -> None:
    with app.engine.begin() as conn:
        conn.execute(text("truncate chunk, corpus_document restart identity cascade"))
    with Session(app.engine) as session, session.begin():
        _insert(session, "enwg-14a", "law", [("§ 14a Abs. 2", LONG, 0.95)], 20, app.dim)

    (passage,) = passages(app)

    assert passage["quote"] == LONG
    assert "excerpt" in passage, passage
    _excerpt, bound = excerpt_api()
    assert 0 < len(passage["excerpt"]) <= bound < len(LONG)


@pytest.mark.parametrize(
    "test",
    [
        test_each_passage_carries_an_excerpt_beside_the_full_quote,
        test_a_long_absatz_is_shown_as_an_excerpt_and_quoted_whole,
    ],
    ids=lambda test: test.__name__.removeprefix("test_").removeprefix("_"),
)
def test_the_found_tests_hold_on_a_busy_machine(
    test: Any, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-572.1 (ruling C-16-13): a test here that expects `found` through the route checks
    the search, not the machine's speed: every search it makes has a deadline above
    `BUSY_SEARCH`, what a busy machine's search may take. Red under the default 6 s deadline.
    The test runs at full speed; it only records the deadlines (`record_deadlines`)."""
    from tests.busy_machine import run_as_test
    from tests.rag.test_legal_reasons_deadline import BUSY_SEARCH, record_deadlines

    with monkeypatch.context() as busy:
        deadlines = record_deadlines(busy)
        run_as_test(test, request)
    assert deadlines, "the test searched"
    assert min(deadlines) > BUSY_SEARCH, f"deadlines {deadlines}: a busy machine outlasts them"
