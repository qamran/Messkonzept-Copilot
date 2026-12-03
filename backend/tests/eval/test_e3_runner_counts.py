"""MKC-39.2 (development agent): coordinator ruling 2 of 03.12.2026 and the runner's edges.

Top-1 counts only for `status == "match"`; an `ambiguous` or conditional result is no answer.
The report shows, per operator, how many scenarios ended ambiguous or conditional, so the
number behind the top-1 share is visible. Also here: a failed advisor call counts against the
LBS share, a failing judge is named, and the user's verified answer is the truth.
"""

from pathlib import Path
from typing import Any

import pytest

from mkc.advisor.explain import Recommendation
from mkc.eval.e3 import e3_report, run_e3
from mkc.eval.e3_sets import load_set
from mkc.eval.report import markdown
from tests.advisor.scenarios import OPERATOR
from tests.eval.test_e3_runner import APPROVED, NOW, TIE, advise, judgement, scenario_set


def run(sets: list[Any], **kwargs: Any) -> Any:
    kwargs.setdefault("concepts", APPROVED)
    kwargs.setdefault("split", "test")
    return run_e3(sets, kwargs.pop("advise", advise), **kwargs)


def test_ambiguous_and_conditional_results_are_counted(tmp_path: Path) -> None:
    """t4 and t5 end conditional, t6 ambiguous (a tie); t1 to t3 are matches."""
    loaded = scenario_set(tmp_path, ("t1", "t2", "t3", "t4", "t5"), extra=TIE)

    metrics = run([loaded]).metrics[OPERATOR]

    assert metrics["scenarios"] == 6
    assert metrics["ambiguous"] == 1
    assert metrics["conditional"] == 2
    assert metrics["top1_concept"] == pytest.approx(4 / 6)  # t3 wrong, t6 a tie


def test_the_counts_are_in_the_report_and_its_markdown(tmp_path: Path) -> None:
    result = run([scenario_set(tmp_path, ("t1", "t4"), extra=TIE)])
    report = e3_report(result, mode="replay")

    assert report["metrics"][OPERATOR]["ambiguous"] == 1
    assert report["metrics"][OPERATOR]["conditional"] == 1
    assert any("ambiguous" in n and "conditional" in n for n in report["notes"])
    text = markdown(report, now=NOW)
    assert "'ambiguous': 1" in text and "'conditional': 1" in text
    statuses = {c["key"]: c["status"] for c in report["cases"]}
    assert statuses == {
        f"{OPERATOR}:t1": "match",
        f"{OPERATOR}:t4": "conditional",
        f"{OPERATOR}:t6": "ambiguous",
    }


def test_a_conditional_result_is_wrong_where_a_concept_is_expected(tmp_path: Path) -> None:
    """t4's site (generation meter open) with concept 3 expected: conditional is no answer."""
    loaded = scenario_set(tmp_path, ("t1", "t4"))
    t4 = next(s for s in loaded.scenarios if s.id == "t4")
    assert advise(t4).status == "conditional"
    path = tmp_path / f"{OPERATOR}.yaml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "expected: {concept: null, lbs: null, questions: [pv.generation_metered]}",
            'expected: {concept: "3", lbs: "9992000000133", lbs_provenance: inferred, '
            "questions: [pv.generation_metered]}",
        ),
        encoding="utf-8",
    )

    result = run([load_set(path)])

    assert {c.id: c.passed for c in result.cases} == {"t1": True, "t4": False}
    assert result.metrics[OPERATOR]["top1_concept"] == pytest.approx(1 / 2)
    assert result.metrics[OPERATOR]["lbs"] == pytest.approx(1 / 2)


def test_a_failed_advisor_call_counts_against_the_lbs_share(tmp_path: Path) -> None:
    def broken(scenario: Any) -> Recommendation:
        if scenario.id == "t1":
            raise RuntimeError("advisor down")
        return advise(scenario)

    metrics = run([scenario_set(tmp_path)], advise=broken).metrics[OPERATOR]

    assert metrics["lbs"] == pytest.approx(0.0)  # t1 failed, t2 provenance, t3 concept
    assert metrics["errors"] == 1
    assert metrics["citation_validity"] == pytest.approx(1.0)  # 4 shown, all valid


def test_a_judge_that_ran_without_any_score_gives_none(tmp_path: Path) -> None:
    def judge(_scenario: Any, _rec: Recommendation) -> Any:
        raise ValueError("no reply")

    result = run([scenario_set(tmp_path)], judge=judge)

    assert result.metrics[OPERATOR]["judge"] is None
    assert result.metrics[OPERATOR]["judge_errors"] == 5
    assert e3_report(result, mode="replay")["prompt_versions"] == ["e3_judge.v1"]


def test_the_judge_is_not_asked_about_a_failed_advisor_call(tmp_path: Path) -> None:
    asked: list[str] = []

    def broken(scenario: Any) -> Recommendation:
        if scenario.id == "t2":
            raise RuntimeError("advisor down")
        return advise(scenario)

    def judge(scenario: Any, _rec: Recommendation) -> Any:
        asked.append(scenario.id)
        return judgement(4)

    metrics = run([scenario_set(tmp_path)], advise=broken, judge=judge).metrics[OPERATOR]

    assert sorted(asked) == ["t1", "t3", "t4", "t5"]
    assert metrics["judged"] == 4 and metrics["judge_errors"] == 0


def test_the_users_verified_answer_is_the_truth(tmp_path: Path) -> None:
    """t3 expects concept 2 (drafted, wrong); the user's verified answer is concept 1."""
    scenario_set(tmp_path)
    path = tmp_path / f"{OPERATOR}.yaml"
    text = path.read_text(encoding="utf-8").replace(
        '    expected: {concept: "2", lbs: "9992000000042", lbs_provenance: stated}\n'
        "    source: drafted\n",
        '    expected: {concept: "2", lbs: "9992000000042", lbs_provenance: stated}\n'
        "    source: drafted\n"
        '    verified: {concept: "1", lbs: "9992000000026", lbs_provenance: stated}\n',
    )
    path.write_text(text, encoding="utf-8")

    result = run([load_set(path)])

    assert {c.id: c.passed for c in result.cases}["t3"] is True
    assert result.metrics[OPERATOR]["top1_concept"] == pytest.approx(1.0)
