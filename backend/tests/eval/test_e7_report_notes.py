"""MKC-52 (test agent, coordinator ruling 4 on the development agent's questions): the
judged report says what the judge saw and that the injection guard did not run.

Under `--judge` the judge gets the passages and the record the answering model was given,
and E7 runs "ask why" without a decision client, so the injection guard is not part of the
measured path. A reader of the report must be able to see both; a report without a judge
says neither.
"""

from decimal import Decimal
from typing import Any


def _result(*, judged: bool) -> Any:
    from mkc.eval import e7

    retrieval = {
        f"{mode}.{name}@{k}": 1.0
        for mode in e7.MODES
        for k in e7.K_VALUES
        for name in ("precision", "recall")
    }
    question = e7.QuestionResult(
        id="q1",
        scored=True,
        retrieval=retrieval,
        answer=e7.ANSWERED if judged else e7.NOT_RUN,
        judged={name: 1.0 for name in e7.JUDGED_METRICS} if judged else {},
    )
    return e7.E7Result(
        split="dev",
        questions=[question],
        gold_unverified=0,
        judged=judged,
        models=["m"] if judged else [],
        prompt_versions=list(e7.JUDGE_PROMPTS) if judged else [],
        spend_eur=Decimal("0.01") if judged else Decimal(0),
    )


def test_a_judged_report_says_what_the_judge_saw_and_that_the_guard_did_not_run() -> None:
    from mkc.eval import e7

    notes = e7.e7_report(_result(judged=True))["notes"]
    assert any("answering model" in n and "judge" in n for n in notes), notes
    assert any("injection guard" in n and "not run" in n for n in notes), notes


def test_a_report_without_a_judge_does_not_mention_the_guard() -> None:
    from mkc.eval import e7

    notes = e7.e7_report(_result(judged=False))["notes"]
    assert not any("injection guard" in n for n in notes), notes
