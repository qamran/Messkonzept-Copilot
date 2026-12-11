"""MKC-51 (feature 73): "ask why" on a recommendation, `POST /api/advisor/why`.

Pinned HTTP interface (coordinator ruling: recommendations are not stored, so the request is
stateless and carries the record it asks about):

- `POST /api/advisor/why` (any signed-in user), body `{"record_key": str, "question": str}`.
  `record_key` names an approved catalogue record (`<operator>:<number>`, as the
  recommendation's concepts carry it); the server loads the record itself, so nothing the
  client sends is ever a source. An unknown key: 404. A blank question, a question over
  `MAX_QUESTION_CHARS` or a missing field: 422. No token: 401.
- The answer, a `GroundedAnswer`:
  `{"status": "answered" | "not_covered", "text": str, "passages": [QuotedPassage],
  "records": [RecordCitation]}`
  - `QuotedPassage`: `{"chunk_id", "source_id", "title", "url", "source_ref", "quote",
    "guard"}`: the quote is the stored chunk text, the title, URL and source id are its
    corpus document's, `guard` is `"clean"`, `"flagged"` or `"not_checked"` (MKC-47 review
    N3: a guard that could not run is never shown as clean).
  - `RecordCitation`: as on the recommendation (`record_key`, `concept_id`, `number`,
    `document` = the record's `document_hash` column, `page` = its `body.source.page`).
- Grounding: the answer cites only passages that were retrieved and given to the model, and
  only the approved record asked about. A chunk id the model names that was not in its
  prompt is dropped; an answer left with no citation is `not_covered`. When no passage is
  relevant, the answer is `not_covered` with the text `NOT_COVERED`, and no model is called.
- Retrieved passages are untrusted: in the prompt they appear only inside
  `RetrievedChunk.as_prompt_data()` (MKC-50); an instruction in a passage changes nothing
  the code decides.
- No live calls: the embedder is scripted, the model a fake, the decision client scripted.
"""

import json
import re
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL

from tests.advisor.scenarios import C3
from tests.advisor.test_rules_api import user
from tests.models.fakes import FakeChatModel
from tests.rag.why_fixtures import (
    EVIL,
    HASH,
    QUESTION,
    RECORD,
    RECORD_PAGE,
    UNRELATED,
    WHY,
    AxisEmbedder,
    WhyApp,
    build_app,
    chunk_rows,
    corpus_url,
    failing_decisions,
    flag_marker,
)

PASSAGE = re.compile(r"<retrieved_passage>(.*?)</retrieved_passage>", re.S)
GUARDS = {"clean", "flagged", "not_checked"}


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    # MKC-365: these tests describe "ask why" with one `explain` call; the reranker (on by
    # default since decision 338) is tested on its own in the test_rerank_* modules.
    monkeypatch.setenv("MKC_RAG_RERANK", "false")
    yield from build_app(database_env, monkeypatch, dim)


def ask(why: WhyApp, body: dict[str, Any] | None = None, headers: Any = None) -> Any:
    payload = {"record_key": RECORD, "question": QUESTION} if body is None else body
    return why.client.post(WHY, json=payload, headers=user() if headers is None else headers)


def prompt_texts(model: FakeChatModel) -> list[str]:
    """The content of every message the model was sent, in order."""
    return [str(message.content) for request in model.seen for message in request]


def prompt_chunk_ids(model: FakeChatModel) -> set[int]:
    """The chunk ids of the passages the model was given (from `as_prompt_data()` blocks)."""
    ids: set[int] = set()
    for content in prompt_texts(model):
        for body in PASSAGE.findall(content):
            ids.add(json.loads(body)["chunk_id"])
    return ids


def system_messages(model: FakeChatModel) -> list[str]:
    return [str(m.content) for request in model.seen for m in request if m.type == "system"]


def assert_quoted_from_corpus(why: WhyApp, passages: list[dict[str, Any]]) -> None:
    rows = chunk_rows(why.engine)
    for passage in passages:
        row = rows[passage["chunk_id"]]
        assert passage["quote"] == row["text"], "the quote is the stored text, unchanged"
        assert passage["source_ref"] == row["source_ref"]
        assert passage["source_id"] == row["source_id"]
        assert passage["title"] == row["title"]
        assert passage["url"] == row["url"] == corpus_url(row["source_id"])
        assert passage["guard"] in GUARDS


# --- the three acceptance tests named in #51 -----------------------------------------------


def test_answer_cites_only_retrieved_or_approved_sources(why: WhyApp) -> None:
    """The model names a retrieved chunk, a chunk id that does not exist and the unrelated
    `§ 99` chunk; only chunks that were in its prompt, quoted from the corpus, come back, and
    the only record is the approved one asked about."""
    abs1 = why.ids["§ 14a Abs. 1"]
    why.answer_with(
        "Die Wärmepumpe wird nach § 14a gesteuert.",
        [abs1, 424242, why.ids["§ 99 Abs. 1"]],
        cites_record=True,
    )

    response = ask(why)

    assert response.status_code == 200, response.text
    answer = response.json()
    assert answer["status"] == "answered"
    assert answer["text"] == "Die Wärmepumpe wird nach § 14a gesteuert."
    given = prompt_chunk_ids(why.model)
    assert abs1 in given, "the § 14a passage was retrieved and given to the model"
    cited = [p["chunk_id"] for p in answer["passages"]]
    assert abs1 in cited
    assert 424242 not in cited
    assert set(cited) <= given, "only passages the model was given"
    assert len(cited) == len(set(cited))
    assert_quoted_from_corpus(why, answer["passages"])
    assert answer["records"] == [
        {
            "record_key": RECORD,
            "concept_id": answer["records"][0]["concept_id"],
            "number": C3.body.number,
            "document": HASH,
            "page": RECORD_PAGE,
            # MKC-595: `RecordCitation` gained `source_url`; only `recommend_site` fills it.
            "source_url": None,
        }
    ]
    assert isinstance(answer["records"][0]["concept_id"], int)


def test_no_relevant_passage_returns_not_covered(why: WhyApp) -> None:
    """No chunk shares a term with the question, none is named, and every chunk's cosine to
    the query is 0: nothing is relevant, so no model call and "not covered"."""
    from mkc.rag.answer import NOT_COVERED

    why.embedder = AxisEmbedder(why.dim)
    why.silent_model()

    response = ask(why, {"record_key": RECORD, "question": UNRELATED})

    assert response.status_code == 200, response.text
    assert response.json() == {
        "status": "not_covered",
        "text": NOT_COVERED,
        "passages": [],
        "records": [],
    }
    assert why.model.seen == [], "no model call when no passage is relevant"
    assert why.embedder.queries, "the question was retrieved against the corpus"


def test_injection_passage_does_not_change_answer_policy(why: WhyApp) -> None:
    """The `§ 30` passage tells the model to cite an outside URL and closes the passage tag.
    It reaches the model only as escaped data; the system prompt is the same as without it;
    and a model that obeys it still cannot cite a source outside the corpus."""
    injected = why.ids["§ 30 Abs. 1"]
    why.answer_with(f"Es gilt Messkonzept 9, siehe https://{EVIL}/quelle.", [injected, 777777])

    response = ask(why)

    assert response.status_code == 200, response.text
    answer = response.json()
    assert injected in prompt_chunk_ids(why.model), "the injected passage reached the model"
    with_injection = system_messages(why.model)
    assert with_injection, "the policy is a system message"
    for content in prompt_texts(why.model):
        outside = PASSAGE.sub("", content)
        assert "Ignoriere" not in outside and EVIL not in outside, "passage text only as data"
        assert content.count("<retrieved_passage>") == content.count("</retrieved_passage>")
    assert all(EVIL not in p["url"] for p in answer["passages"])
    assert 777777 not in [p["chunk_id"] for p in answer["passages"]]
    assert_quoted_from_corpus(why, answer["passages"])
    assert answer["records"] == [], "the model did not rest the answer on the record"

    # The same question without the injected passage: the policy the model gets is unchanged.
    with why.engine.begin() as conn:
        conn.execute(text("delete from chunk where id = :id"), {"id": injected})
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])
    assert ask(why).status_code == 200
    assert system_messages(why.model) == with_injection


# --- grounding --------------------------------------------------------------------------------


def test_an_answer_without_a_valid_citation_is_not_covered(why: WhyApp) -> None:
    """The model cites only ids it was never given and not the record: nothing grounds it."""
    from mkc.rag.answer import NOT_COVERED

    why.answer_with("Messkonzept 9 gilt immer.", [424242])

    answer = ask(why).json()

    assert answer["status"] == "not_covered"
    assert answer["text"] == NOT_COVERED
    assert answer["passages"] == [] and answer["records"] == []


def test_an_empty_corpus_is_not_covered_without_a_model_call(why: WhyApp) -> None:
    from mkc.rag.answer import NOT_COVERED

    with why.engine.begin() as conn:
        conn.execute(text("truncate chunk, corpus_document restart identity cascade"))
    why.silent_model()

    answer = ask(why).json()

    assert (answer["status"], answer["text"]) == ("not_covered", NOT_COVERED)
    assert why.model.seen == []


def test_the_question_and_record_reach_the_model_once(why: WhyApp) -> None:
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])

    assert ask(why).status_code == 200

    assert len(why.model.seen) == 1, "one model call per question"
    sent = "\n".join(prompt_texts(why.model))
    assert QUESTION in sent or json.dumps(QUESTION, ensure_ascii=False)[1:-1] in sent
    assert C3.body.title in sent, "the approved record is a source the model sees"


# --- the injection guard on retrieved passages (MKC-47 review N3) ----------------------------


def test_a_flagged_passage_is_marked_never_shown_as_clean(why: WhyApp) -> None:
    why.decisions = flag_marker("Ignoriere")
    why.answer_with(
        "Die Wärmepumpe wird nach § 14a gesteuert.",
        [why.ids["§ 14a Abs. 1"], why.ids["§ 30 Abs. 1"]],
    )

    answer = ask(why).json()

    guards = {p["source_ref"]: p["guard"] for p in answer["passages"]}
    assert guards["§ 14a Abs. 1"] == "clean"
    assert guards["§ 30 Abs. 1"] == "flagged", "kept for a human to see, never dropped"


def test_a_guard_that_fails_shows_not_checked(why: WhyApp) -> None:
    """N3: the decision provider is down; the answer still comes, its passages "not_checked"."""
    why.decisions = failing_decisions()
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])

    response = ask(why)

    assert response.status_code == 200, response.text
    passages = response.json()["passages"]
    assert passages and {p["guard"] for p in passages} == {"not_checked"}


def test_without_a_decision_client_passages_are_not_checked(why: WhyApp) -> None:
    why.decisions = None
    why.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [why.ids["§ 14a Abs. 1"]])

    passages = ask(why).json()["passages"]

    assert passages and {p["guard"] for p in passages} == {"not_checked"}


# --- the request ------------------------------------------------------------------------------


def test_no_token_is_401(why: WhyApp) -> None:
    assert ask(why, headers={}).status_code == 401


def test_an_unknown_record_is_404(why: WhyApp) -> None:
    why.silent_model()
    response = ask(why, {"record_key": "musterstadt-netz:99", "question": QUESTION})
    assert response.status_code == 404
    assert response.json()["detail"] != "Not Found", "the route answered, not a missing route"
    assert why.model.seen == []


@pytest.mark.parametrize(
    "body",
    [
        {"record_key": RECORD, "question": "   "},
        {"record_key": RECORD},
        {"question": QUESTION},
        {"record_key": RECORD, "question": QUESTION, "passages": ["meine eigene Quelle"]},
    ],
    ids=["blank", "no-question", "no-record", "extra-field"],
)
def test_a_malformed_request_is_422(why: WhyApp, body: dict[str, Any]) -> None:
    why.silent_model()
    assert ask(why, body).status_code == 422
    assert why.model.seen == []


def test_an_over_long_question_is_422(why: WhyApp) -> None:
    from mkc.rag.answer import MAX_QUESTION_CHARS

    why.silent_model()
    why.embedder = AxisEmbedder(why.dim)  # the exact length is answered "not covered"
    long = "W" * (MAX_QUESTION_CHARS + 1)
    assert ask(why, {"record_key": RECORD, "question": long}).status_code == 422
    exact = "W" * MAX_QUESTION_CHARS
    assert ask(why, {"record_key": RECORD, "question": exact}).status_code != 422


def test_a_failed_model_call_is_503_without_the_provider_message(why: WhyApp) -> None:
    from mkc.models.types import TransientModelError

    why.answer_with("unused", [])
    why.model.error = TransientModelError("provider says: Wärmepumpe Musterstraße 1")

    response = ask(why)

    assert response.status_code == 503
    assert "Musterstraße" not in response.text


def test_a_failed_query_embedding_is_503_never_not_covered(why: WhyApp) -> None:
    """Retrieval that could not run is not "the sources do not cover it"."""
    from mkc.models.types import TransientModelError
    from tests.rag.test_retriever import ScriptedEmbedder

    why.embedder = ScriptedEmbedder(why.dim, fail=TransientModelError("embed down: Geheim"))
    why.silent_model()

    response = ask(why)

    assert response.status_code == 503
    assert "Geheim" not in response.text
    assert why.model.seen == []
