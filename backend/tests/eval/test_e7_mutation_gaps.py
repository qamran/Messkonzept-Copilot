"""MKC-52 (test agent): tests for the mutation pass's survivors that matter.

Each test names the hand mutant it kills (the lane file's "Mutation pass (MKC-52)"):

- E8: a case passes only when hybrid recall@5 is 1.0, not when it is above 0;
- E9: `gold_unverified` counts the slots without a user verdict, not the rejected ones;
- E11: a question that retrieved nothing is `no_context` and never reaches the answer step;
- S3: `disagreements` leaves out a slot the user has already verified (either way);
- A2: a "not covered" `SourcedAnswer` still carries the approved record.

No model, embedding or network call.
"""

import textwrap
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from mkc.models.client import ModelClient
from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import MapEmbedder, judge_model
from tests.models.test_client import Built, config
from tests.rag.why_fixtures import RECORD, UNRELATED, AxisEmbedder, WhyApp, build_app

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def _load(tmp_path: Path, content: str) -> Any:
    from mkc.eval.e7_set import load_questions

    path = tmp_path / "questions.yaml"
    path.write_text(content, encoding="utf-8")
    return load_questions(path)


def test_a_case_with_half_its_gold_found_does_not_pass() -> None:
    from mkc.eval import e7

    def question(key: str, recall: float) -> Any:
        retrieval = {
            f"{mode}.{name}@{k}": recall
            for mode in e7.MODES
            for k in e7.K_VALUES
            for name in ("precision", "recall")
        }
        return e7.QuestionResult(id=key, scored=True, retrieval=retrieval)

    result = e7.E7Result(
        split="dev",
        questions=[question("half", 0.5), question("none", 0.0), question("all", 1.0)],
        gold_unverified=0,
        judged=False,
        spend_eur=Decimal(0),
    )
    cases = {case["key"]: case["passed"] for case in e7.e7_report(result)["cases"]}
    assert cases == {"half": False, "none": False, "all": True}


def test_gold_unverified_leaves_out_the_slots_the_user_has_judged(
    e7_session: Session, tmp_path: Path, dim: int
) -> None:
    from mkc.eval import e7

    judged = fx.QUESTIONS.replace(
        'source_ref: "§ 29 Abs. 1", check: true, verified: null',
        'source_ref: "§ 29 Abs. 1", check: true, verified: true',
    ).replace(
        'source_ref: "§ 3 Abs. 1", check: true, verified: null}\n  - id: d2',
        'source_ref: "§ 3 Abs. 1", check: true, verified: false}\n  - id: d2',
    )
    assert judged.count("verified: true") == 1 and judged.count("verified: false") == 1
    result = e7.run_e7(e7_session, _load(tmp_path, judged), split="dev", embedder=MapEmbedder(dim))
    assert result.gold_unverified == 2, "d2's and d3's slots; d1's two have a verdict"


def test_a_question_that_retrieved_nothing_never_reaches_the_answer_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dim: int
) -> None:
    from mkc.eval import e7

    def judge_called(*_args: Any) -> dict[str, Any]:
        raise AssertionError("nothing to judge")

    def answer(_question: str, _contexts: list[Any]) -> Any:
        raise AssertionError("no context: the answer step must not run")

    monkeypatch.setattr("mkc.eval.e7.retrieve", lambda *_args, **_kwargs: [])
    client = ModelClient(config(), Built(judge_model(judge_called)), mode="live")  # type: ignore[arg-type]
    result = e7.run_e7(
        cast(Session, None),
        _load(tmp_path, fx.QUESTIONS),
        split="dev",
        embedder=MapEmbedder(dim),
        client=client,
        answer=answer,
    )
    assert [q.answer for q in result.questions] == [e7.NO_CONTEXT] * 3
    assert e7.e7_report(result)["answers"] == {e7.NO_CONTEXT: 3}


def test_disagreements_leave_out_what_the_user_has_verified(tmp_path: Path) -> None:
    from mkc.eval.e7_set import disagreements

    def item(key: str, verified: str) -> str:
        return textwrap.dedent(
            f"""\
              - id: {key}
                split: dev
                question: "Frage {key}?"
                source: "MsbG § 29"
                gold:
                  - {{source_id: msbg, source_ref: "§ 29", check: false, verified: {verified}}}
            """
        )

    content = "set: e7\nitems:\n" + item("open", "null") + item("kept", "true")
    content += item("rejected", "false")
    assert disagreements(_load(tmp_path, content)) == ["open"]


def test_a_not_covered_answer_still_carries_the_record(why: WhyApp) -> None:
    from mkc.rag.answer import answer_why_sourced

    why.silent_model()
    with Session(why.engine) as session:
        result = answer_why_sourced(
            session,
            RECORD,
            UNRELATED,
            client=why.model_client,
            embedder=AxisEmbedder(why.dim),
            decisions=None,
        )
    assert result.answer.status == "not_covered" and result.sent == ()
    assert result.record["record_key"] == RECORD
