"""MKC-436 item 6 (E7): the reason counts are honest (red tests, lane A, wave 12; PR #427
notes 2 and 3).

- Note 2: on the product path (`why_answerer`), a question with no `record_key` has no "why"
  to answer whatever was retrieved. Today `run_e7` returns `no_context` before the answer step
  when hybrid retrieved nothing, so such a question is counted `no_context`, not
  `no_record_key`. Pinned: it is `no_record_key`; a question with a `record_key` that
  retrieved nothing stays `no_context` and still never reaches the answer step (the E11 gap
  test in `test_e7_mutation_gaps.py`, a plain answerer, stays green).
- Note 3: `why_answerer` finds a question's record by its text, so two questions with one
  text (a set `run_e7` gets unchecked) both use the last one's `record_key`. Pinned: each
  question is answered against its own `record_key`.

How (an answerer that sees the question, not only its text, or a check in `run_e7` for the
product path) is the development agent's. No database, model or network call: `retrieve` and
`answer_why_sourced` are replaced.
"""

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from sqlalchemy.orm import Session

from mkc.models.client import ModelClient
from mkc.rag.retriever import RetrievedChunk
from tests.eval.e7_fixtures import MapEmbedder, judge_model
from tests.models.test_client import Built, config

DIM = 4
GOLD = "[{source_id: null, source_ref: null, check: null, verified: null}]"


def _questions(tmp_path: Path, *items: tuple[str, str, str | None]) -> Any:
    from mkc.eval.e7_set import load_questions

    lines = ["set: e7", "items:"]
    for qid, text, record_key in items:
        lines += [f"  - id: {qid}", "    split: dev", f'    question: "{text}"',
                  '    source: "EnWG § 14a"', f"    gold: {GOLD}"]  # fmt: skip
        if record_key is not None:
            lines.append(f'    record_key: "{record_key}"')
    path = tmp_path / "questions.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return load_questions(path)


def _client() -> ModelClient:
    def judge(*_args: Any) -> dict[str, Any]:
        raise AssertionError("nothing is judged here")

    return ModelClient(config(), Built(judge_model(judge)), mode="live")  # type: ignore[arg-type]


@dataclass
class _Sources:
    """A session that answers only `run_e7`'s source-id lookup of the retrieved chunks."""

    def execute(self, *_args: Any, **_kwargs: Any) -> list[Any]:
        return [SimpleNamespace(id=1, source_id="enwg-14a")]


CHUNK = RetrievedChunk(chunk_id=1, score=1.0, source_ref="§ 14a Abs. 1", text="Modul 2.")


def _run(session: Any, questions: Any) -> Any:
    from mkc.eval import e7

    client, embedder = _client(), MapEmbedder(DIM)
    answer = e7.why_answerer(cast(Session, session), questions, client=client, embedder=embedder)
    return e7.run_e7(cast(Session, session), questions, split="dev", embedder=embedder,
                     client=client, answer=answer)  # fmt: skip


def test_no_record_key_is_counted_before_no_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.eval import e7

    def never(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("nothing was retrieved: the product is never asked")

    monkeypatch.setattr("mkc.eval.e7.retrieve", lambda *_args, **_kwargs: [])
    monkeypatch.setattr("mkc.eval.e7.answer_why_sourced", never)
    questions = _questions(
        tmp_path,
        ("q1", "Warum Modul 2?", None),
        ("q2", "Warum Modul 1?", "musterstadt-netz:1"),
    )
    result = _run(None, questions)
    assert [q.answer for q in result.questions] == [e7.NO_RECORD_KEY, e7.NO_CONTEXT]
    assert e7.e7_report(result)["answers"] == {e7.NO_RECORD_KEY: 1, e7.NO_CONTEXT: 1}


def test_each_question_is_answered_against_its_own_record_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.eval import e7

    asked: list[tuple[str, str]] = []

    def sourced(_session: Any, record_key: str, question: str, **_kwargs: Any) -> Any:
        asked.append((record_key, question))
        return SimpleNamespace(answer=SimpleNamespace(status="not_covered"))

    monkeypatch.setattr("mkc.eval.e7.retrieve", lambda *_args, **_kwargs: [CHUNK])
    monkeypatch.setattr("mkc.eval.e7.answer_why_sourced", sourced)
    questions = _questions(
        tmp_path,
        ("q1", "Warum Modul 2?", "musterstadt-netz:1"),
        ("q2", "Warum Modul 2?", "musterstadt-netz:2"),
    )
    result = _run(_Sources(), questions)
    assert asked == [
        ("musterstadt-netz:1", "Warum Modul 2?"),
        ("musterstadt-netz:2", "Warum Modul 2?"),
    ]
    assert [q.answer for q in result.questions] == [e7.NOT_COVERED, e7.NOT_COVERED]
