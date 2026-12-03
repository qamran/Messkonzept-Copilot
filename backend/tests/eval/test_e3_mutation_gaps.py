"""MKC-39 (test agent): gap tests from the mutation pass on `mkc.eval.e3` and `e3_sets`.

Each test kills one mutant that the other E3 tests let through:

- top-1 read from one shown concept whatever the status (ruling 2: only `match` counts);
- a failed advisor call left out of the LBS share instead of counted as wrong;
- a question key asked twice counted twice in the precision;
- a failed advisor call scored right where no concept is expected;
- a provenance without an LBS code accepted by `check_set`.
"""

from pathlib import Path
from typing import Any

import pytest

from mkc.advisor.explain import Recommendation
from mkc.eval.e3 import run_e3
from mkc.eval.e3_sets import Expected, check_set
from tests.advisor.scenarios import OPERATOR
from tests.eval.test_e3_runner import APPROVED, advise, scenario_set


def run(sets: list[Any], adviser: Any = advise) -> Any:
    return run_e3(sets, adviser, concepts=APPROVED, split="test")


def breaking(scenario_id: str) -> Any:
    def broken(scenario: Any) -> Recommendation:
        if scenario.id == scenario_id:
            raise RuntimeError("advisor down")
        return advise(scenario)

    return broken


def test_one_shown_concept_without_a_match_is_no_top1_answer(tmp_path: Path) -> None:
    """t1's recommendation (one concept, the expected one) with the status of a tie."""

    def unconfirmed(scenario: Any) -> Recommendation:
        return advise(scenario).model_copy(update={"status": "ambiguous"})

    result = run([scenario_set(tmp_path, ("t1",))], unconfirmed)

    assert [c.passed for c in result.cases] == [False]
    metrics = result.metrics[OPERATOR]
    assert metrics["top1_concept"] == pytest.approx(0.0)
    assert metrics["lbs"] == pytest.approx(0.0)
    assert metrics["ambiguous"] == 1


def test_a_failed_advisor_call_stays_in_the_lbs_denominator(tmp_path: Path) -> None:
    """t1 is right, t2 fails, t3 has the wrong concept: 1 of the 3 that expect a code."""
    metrics = run([scenario_set(tmp_path)], breaking("t2")).metrics[OPERATOR]

    assert metrics["errors"] == 1
    assert metrics["lbs"] == pytest.approx(1 / 3)


def test_a_failed_advisor_call_is_wrong_where_no_concept_is_expected(tmp_path: Path) -> None:
    """t4 expects no concept; a failed call is not that answer. t1, t2 and t5 are right."""
    result = run([scenario_set(tmp_path)], breaking("t4"))

    assert {c.id: c.passed for c in result.cases}["t4"] is False
    assert result.metrics[OPERATOR]["top1_concept"] == pytest.approx(3 / 5)


def test_a_question_asked_twice_counts_once(tmp_path: Path) -> None:
    """t4 asks its one expected key; the same key twice is still one asked key."""

    def twice(scenario: Any) -> Recommendation:
        rec = advise(scenario)
        return rec.model_copy(update={"questions": [*rec.questions, *rec.questions]})

    plain = run([scenario_set(tmp_path, ("t4",))]).metrics[OPERATOR]
    metrics = run([scenario_set(tmp_path, ("t4",))], twice).metrics[OPERATOR]

    assert plain["question_precision"] == pytest.approx(1.0)
    assert metrics["question_precision"] == pytest.approx(1.0)
    assert metrics["question_recall"] == pytest.approx(1.0)


def test_a_provenance_without_an_lbs_code_is_refused(tmp_path: Path) -> None:
    loaded = scenario_set(tmp_path, ("t1", "t4"))
    scenarios = [
        s.model_copy(update={"expected": Expected(lbs_provenance="stated")}) if s.id == "t4" else s
        for s in loaded.scenarios
    ]

    problems = check_set(loaded.model_copy(update={"scenarios": scenarios}))

    assert len(problems) == 1
    assert "t4" in problems[0] and "provenance" in problems[0]
