"""MKC-51 mutation pass: the gaps the test agent's mutants found in `mkc.rag.answer`,
`mkc.api.why`, the config floor and the recommend route.

- The documented constants: `NOT_COVERED`, `LINK_REMOVED`, `MAX_QUESTION_CHARS` (the UI's
  text box has the same 1000) and `LEGAL_K`.
- The citation policy after the model call: a passage id named twice is cited once; an answer
  that rests on the approved record only is answered, with the record and no passage.
- The question is data with no `<` or `>` in it (each escape on its own).
- The route: an unknown record is 404 even without an embedder; a record key over 200
  characters is 422; the 503 path logs no provider message.
- `MKC_RAG_MIN_COSINE` takes the whole cosine range (-1 to 1).
- The recommend route passes its decision client to the legal reasons (a flagged passage is
  shown flagged), and a database error while quoting leaves the session usable (a savepoint).
"""

import logging
import re
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv
from tests.advisor.test_rules_api import user
from tests.rag.test_legal_reasons_api import SITE
from tests.rag.test_why_api import prompt_texts
from tests.rag.why_fixtures import RECOMMEND, RECORD, WHY, WhyApp, build_app, flag_marker

QUESTION = "Warum gilt § 14a für meine Wärmepumpe?"
SECRET = "Musterstraße 7 Geheim"


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    """MKC-572.1 (ruling C-16-13): the searches run under `FOUND_DEADLINE`, not the default
    6 s a busy machine's search may outlast; nothing hangs here, so it is setup, not a bound."""
    from tests.rag.test_legal_reasons_deadline import ENV, FOUND_DEADLINE

    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    # MKC-365: these tests describe "ask why" with one `explain` call; the reranker (on by
    # default since decision 338) is tested on its own in the test_rerank_* modules.
    monkeypatch.setenv("MKC_RAG_RERANK", "false")
    yield from build_app(database_env, monkeypatch, dim)


def ask(why: WhyApp, question: str = QUESTION, record_key: str = RECORD) -> Any:
    return why.client.post(
        WHY, json={"record_key": record_key, "question": question}, headers=user()
    )


# --- the documented constants -----------------------------------------------------------------


def test_the_documented_texts_and_limits() -> None:
    from mkc.rag.answer import LEGAL_K, LINK_REMOVED, MAX_QUESTION_CHARS, NOT_COVERED

    assert NOT_COVERED == "Not covered by the sources."
    assert LINK_REMOVED == "[link removed]"
    assert MAX_QUESTION_CHARS == 1000, "the UI's text box takes 1000 characters too"
    assert LEGAL_K == 3


def test_the_recommendation_quotes_up_to_legal_k_passages(why: WhyApp) -> None:
    """The fixture corpus has three passages above the floor: all three are quoted."""
    from mkc.rag.answer import LEGAL_K

    response = why.client.post(RECOMMEND, json=SITE, headers=user())

    assert response.status_code == 200, response.text
    assert len(response.json()["legal_reasons"]["passages"]) == LEGAL_K


# --- the citation policy after the model call ------------------------------------------------


def test_a_passage_named_twice_is_cited_once(why: WhyApp) -> None:
    abs1 = why.ids["§ 14a Abs. 1"]
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [abs1, abs1])

    answer = ask(why).json()

    assert [p["chunk_id"] for p in answer["passages"]] == [abs1]


def test_an_answer_on_the_record_alone_is_answered(why: WhyApp) -> None:
    why.answer_with("Messkonzept 3 gilt laut Katalog.", [], cites_record=True)

    answer = ask(why).json()

    assert answer["status"] == "answered"
    assert answer["passages"] == []
    assert [r["record_key"] for r in answer["records"]] == [RECORD]


# --- the question is data ---------------------------------------------------------------------


def test_the_question_tag_holds_no_angle_bracket(why: WhyApp) -> None:
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])

    assert ask(why, "a < b und c > d bei § 14a?").status_code == 200

    bodies = [
        b
        for t in prompt_texts(why.model)
        for b in re.findall(r"<question>(.*?)</question>", t, re.S)
    ]
    assert len(bodies) == 1
    assert "<" not in bodies[0] and ">" not in bodies[0]


# --- the route ---------------------------------------------------------------------------------


def test_an_unknown_record_is_404_even_without_an_embedder(why: WhyApp) -> None:
    why.embedder = None
    why.silent_model()

    assert ask(why, record_key="musterstadt-netz:99").status_code == 404


def test_a_record_key_over_200_characters_is_422(why: WhyApp) -> None:
    why.silent_model()

    assert ask(why, record_key="m" * 201).status_code == 422
    assert ask(why, record_key="m" * 200).status_code == 404


def test_the_unavailable_answer_logs_no_provider_message(
    why: WhyApp, caplog: pytest.LogCaptureFixture
) -> None:
    from mkc.models.types import TransientModelError

    why.answer_with("unused", [])
    why.model.error = TransientModelError(f"provider says: {SECRET}")

    with caplog.at_level(logging.DEBUG):
        assert ask(why).status_code == 503

    assert caplog.records, "the failure is logged"
    for record in caplog.records:
        assert SECRET not in record.getMessage()


# --- the floor's range --------------------------------------------------------------------------


def test_the_floor_takes_the_whole_cosine_range(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.config import Settings

    monkeypatch.setenv("MKC_RAG_MIN_COSINE", "-1.0")
    assert Settings().rag_min_cosine == -1.0
    monkeypatch.setenv("MKC_RAG_MIN_COSINE", "-1.01")
    with pytest.raises(ValueError):
        Settings()


# --- the recommend route ------------------------------------------------------------------------


def test_the_recommendation_shows_a_flagged_passage_flagged(why: WhyApp) -> None:
    """The route hands its decision client to the legal reasons."""
    why.decisions = flag_marker("Ignoriere")

    response = why.client.post(RECOMMEND, json=SITE, headers=user())

    guards = {p["source_ref"]: p["guard"] for p in response.json()["legal_reasons"]["passages"]}
    assert guards["§ 30 Abs. 1"] == "flagged"
    assert guards["§ 14a Abs. 1"] == "clean"


def test_the_session_stays_usable_after_a_database_error_while_quoting(
    why: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The quoting step runs in its own savepoint too."""
    from mkc.rag.answer import find_legal_reasons
    from tests.rag.test_retriever import ScriptedEmbedder

    def broken(session: Session, *_args: Any) -> Any:
        session.execute(text("select 1 / 0"))

    monkeypatch.setattr("mkc.rag.answer._quote", broken)
    site = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2)
    with Session(why.engine) as session, session.begin():
        reasons = find_legal_reasons(
            session, site, embedder=ScriptedEmbedder(why.dim), decisions=None
        )
        assert reasons.status == "unavailable"
        assert session.execute(text("select 1")).scalar() == 1


@pytest.mark.parametrize(
    "test",
    [
        test_the_recommendation_quotes_up_to_legal_k_passages,
        test_the_recommendation_shows_a_flagged_passage_flagged,
    ],
    ids=lambda test: test.__name__.removeprefix("test_").removeprefix("_"),
)
def test_the_found_tests_hold_on_a_busy_machine(
    test: Any, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-572.1 (ruling C-16-13): a test here that expects `found` through the route checks
    the search, not the machine's speed: every search it makes has a deadline above
    `BUSY_SEARCH`. Red under the default 6 s deadline."""
    from tests.busy_machine import run_as_test
    from tests.rag.test_legal_reasons_deadline import BUSY_SEARCH, record_deadlines

    with monkeypatch.context() as busy:
        deadlines = record_deadlines(busy)
        run_as_test(test, request)
    assert deadlines, "the test searched"
    assert min(deadlines) > BUSY_SEARCH, f"deadlines {deadlines}: a busy machine outlasts them"
