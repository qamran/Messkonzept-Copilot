"""MKC-394 mutation pass: gap tests for the survivors that matter (test agent).

- Q2: the query's cut falls on a space, so no word is left half (decision 192).
- Q3: `recommended_concepts` keeps the recommendation's order, not the catalogue's (answer 10).
- E1: a sentence scoring at least half the best one joins the excerpt (decision 191).
- E2: an abbreviation such as "bzw." before a capital does not end a sentence.
- E4: a window over one long sentence holds the bound with its leading "… " counted.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from mkc.advisor.facts import SiteFacts
from mkc.rag.excerpt import ELLIPSIS, GAP, MAX_EXCERPT_CHARS, excerpt, sentences
from tests.advisor.scenarios import C2, C3, C8
from tests.rag.test_legal_query_concepts import abgrenzung
from tests.rag.why_fixtures import WhyApp, build_app

FILLER = "Der Betreiber veröffentlicht die Bedingungen in einer leicht zugänglichen Form."


def test_the_query_is_cut_on_a_space_not_inside_a_word() -> None:
    from mkc.rag.answer import MAX_QUESTION_CHARS, legal_query

    for pad in range(19):  # every offset of the repeated words against the bound
        title = "x" * pad + " " + "Speicher Erzeugung " * 60
        query = legal_query(SiteFacts(operator_id="x"), concept=abgrenzung(title, 1))
        assert len(query) <= MAX_QUESTION_CHARS, len(query)
        words = {"Messstellenbetrieb", "Messkonzept", "Speicher", "Erzeugung", "x" * pad}
        assert set(query.split()) <= words, (pad, query[-40:])


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def test_recommended_concepts_keep_the_recommendations_order(app: WhyApp) -> None:
    from mkc.rag.answer import recommended_concepts

    with Session(app.engine) as session:
        keys = [C8.record_key, "musterstadt-netz:99", C2.record_key, C3.record_key]
        found = recommended_concepts(session, keys)

    assert [c.body.title for c in found] == [C8.body.title, C2.body.title, C3.body.title]


def test_a_sentence_with_half_the_best_score_joins_the_excerpt() -> None:
    text = "§ 1 Zweck\n" + " ".join(
        [
            "Ein Stromspeicher wird gemessen.",
            *[FILLER] * 6,
            "Der Stromspeicher dient der Einspeisung.",
        ]
    )

    found = excerpt(text, "Stromspeicher Einspeisung")

    assert (
        found
        == "Ein Stromspeicher wird gemessen." + GAP + "Der Stromspeicher dient der Einspeisung."
    )


def test_an_abbreviation_before_a_capital_does_not_end_a_sentence() -> None:
    assert sentences("Die Regel bzw. Ausnahme gilt. Der Rest folgt.") == [
        "Die Regel bzw. Ausnahme gilt.",
        "Der Rest folgt.",
    ]


def test_a_window_counts_its_leading_ellipsis_in_the_bound() -> None:
    text = "a " * 100 + "Stromspeicher " + "a " * 300 + "Ende."

    found = excerpt(text, "Stromspeicher")

    assert found.startswith(ELLIPSIS + " "), found[:20]
    assert "Stromspeicher" in found
    assert len(found) <= MAX_EXCERPT_CHARS, len(found)
