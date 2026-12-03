"""MKC-39 (feature 56, design 11.4 E3): the E3 runner and its report, on fakes.

Coordinator ruling 3: the report gives top-1 concept accuracy, LBS accuracy, citation
validity, question precision and the judge scores, per operator, on the test split, with the
drafted and derived counts. The live advisor run and the live judge are MKC-365's; here the
advisor is the real `mkc.advisor.explain.recommend` over the synthetic `musterstadt-netz`
catalogue and rules of `tests.advisor.scenarios`, and the judge is a plain function.

Pinned interface, `mkc.eval.e3` (the scenario set is `mkc.eval.e3_sets`, see
`test_e3_sets.py`; `Judgement` and `RUBRIC` are `mkc.eval.e3_judge`'s, see `test_e3_judge.py`):

- `run_e3(sets, advise, *, concepts, split, judge=None) -> result`. `advise(scenario)` returns
  the scenario's `Recommendation`; `concepts` is the approved catalogue (every operator's)
  the citations are checked against (`mkc.advisor.explain.check_citations`); `judge(scenario,
  recommendation)` returns a `Judgement` or raises. Only the scenarios of `split` run. An
  operator with no approved record in `concepts` is not run: its scenarios are not advised,
  it has no metrics, and the report names it (`not_run` and a note).
- `result.cases`: one per scenario run, each with `.operator`, `.id`, `.passed` and `.error`
  (None, or the text of what `advise` raised). `result.metrics[operator]` holds:
  - `scenarios`, `derived`, `drafted`: counts of the split's scenarios;
  - `top1_concept`: the share whose top-1 answer is the expected concept. The top-1 answer is
    the shown concept's number when the recommendation confirms exactly one concept, else
    None (a tie, `ambiguous`, is not a top-1 answer; neither is a conditional concept). An
    expected concept of null is right when the top-1 answer is None. A case whose `advise`
    raised is wrong;
  - `lbs`: among the scenarios that expect an LBS code, the share whose top-1 concept shows
    that code with the expected provenance (`stated` or `inferred`); None when no scenario
    expects a code;
  - `citation_validity`: among the scenarios whose recommendation shows a concept (confirmed
    or conditional), the share that passes `check_citations`;
  - `question_precision` / `question_recall`: the asked questions are the fact keys
    (`OpenQuestion.field`) of the recommendation's questions; precision is the share of all
    asked keys that the scenario expects, recall the share of all expected keys that were
    asked, summed over the split; None when the denominator is 0;
  - `judge`: `{rubric name: mean score}` over the judged cases, None when no judge ran;
    `judged` and `judge_errors`: counts. A judge that raises leaves its case unjudged and
    changes no other metric.
  A case passes when its top-1 answer is right, its LBS is right (when one is expected) and
  its citations are valid (when it shows a concept).
- `e3_report(result, *, mode) -> dict`, written by `mkc.eval.report.write_report` and diffed
  by `regressions`: `suite == "e3"`, `split`, `mode`, `set_sizes` (`{operator: count}`),
  `prompt_versions` (`["e3_judge.v1"]` when a judge ran, else `[]`), `metrics` (as above),
  `notes` (an operator with drafted expected answers is named with the word "drafted"),
  `not_run`, and `cases` with `key == "<operator>:<id>"` and `passed`.
"""

import importlib
import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from mkc.advisor.explain import Recommendation, recommend
from mkc.eval.report import regressions, write_report
from mkc.models.types import ModelError
from tests.advisor.scenarios import CATALOGUE, OPERATOR, RULES

HASH = "e" * 64
APPROVED = [c.model_copy(update={"document_hash": HASH}) for c in CATALOGUE]
NOW = datetime(2026, 12, 3, 12, 0)


def e3() -> ModuleType:
    """Imported per test, so a missing module fails each test, not the collection."""
    return importlib.import_module("mkc.eval.e3")


def e3_sets() -> ModuleType:
    return importlib.import_module("mkc.eval.e3_sets")


def e3_judge() -> ModuleType:
    return importlib.import_module("mkc.eval.e3_judge")


# --- the synthetic set ----------------------------------------------------------------------
# What `recommend` answers for each site (over RULES and APPROVED):
#   t1 PV metered            -> match 3, LBS 9992000000133 inferred
#   t2 heat pump Modul 2     -> match 5, LBS 9992000000068 stated
#   t3 no PV                 -> match 1, LBS 9992000000026 stated
#   t4 generation meter open -> conditional 2, 8, 3; asks pv.generation_metered
#   t5 battery inverter open -> conditional 4; asks battery.inverter
#   d1 PV surplus (dev)      -> ambiguous 2, 8

DEV_SCENARIO = """\
  - id: d1
    split: dev
    text: Haus mit PV-Anlage, 9,5 kWp, Überschusseinspeisung, ohne Erzeugungszähler.
    facts: {pv: {kwp: 9.5, feed_in: surplus, generation_metered: false}}
    expected: {concept: "2", lbs: "9992000000042", lbs_provenance: stated}
    source: derived
    derived_from: ["musterstadt-netz:2"]
"""

TEST_SCENARIOS = {
    # right on every count
    "t1": """\
  - id: t1
    split: test
    text: Haus mit PV-Anlage, 9,5 kWp, Überschusseinspeisung, eigener Erzeugungszähler.
    facts: {pv: {kwp: 9.5, feed_in: surplus, generation_metered: true}}
    expected: {concept: "3", lbs: "9992000000133", lbs_provenance: inferred}
    source: derived
    derived_from: ["musterstadt-netz:3"]
""",
    # right concept, wrong LBS provenance
    "t2": """\
  - id: t2
    split: test
    text: Einfamilienhaus mit Wärmepumpe nach Modul 2.
    facts: {sve: [{type: heat_pump, modul14a: 2}]}
    expected: {concept: "5", lbs: "9992000000068", lbs_provenance: inferred}
    source: derived
    derived_from: ["musterstadt-netz:5"]
""",
    # wrong concept (and so wrong LBS)
    "t3": """\
  - id: t3
    split: test
    text: Einfamilienhaus ohne PV-Anlage und ohne Wärmepumpe.
    facts: {}
    expected: {concept: "2", lbs: "9992000000042", lbs_provenance: stated}
    source: drafted
""",
    # no confirmed concept expected; the one asked question is expected
    "t4": """\
  - id: t4
    split: test
    text: Haus mit PV-Anlage, 9,5 kWp, Überschuss; ob ein Erzeugungszähler da ist, ist offen.
    facts: {pv: {kwp: 9.5, feed_in: surplus}, unknown: [pv.generation_metered]}
    expected: {concept: null, lbs: null, questions: [pv.generation_metered]}
    source: derived
    derived_from: ["musterstadt-netz:3"]
""",
    # no confirmed concept expected; the asked question is not expected
    "t5": """\
  - id: t5
    split: test
    text: Haus mit PV-Anlage und Batteriespeicher; der Wechselrichter ist nicht bekannt.
    facts:
      pv: {kwp: 9.5, feed_in: surplus, generation_metered: false}
      battery: {present: true}
      unknown: [battery.inverter]
    expected: {concept: null, lbs: null}
    source: drafted
""",
}

TIE = """\
  - id: t6
    split: test
    text: PV-Anlage mit Überschusseinspeisung, 9,5 kWp, kein eigener Erzeugungszähler.
    facts: {pv: {kwp: 9.5, feed_in: surplus, generation_metered: false}, extra_households: 0}
    expected: {concept: "2", lbs: "9992000000042", lbs_provenance: stated}
    source: derived
    derived_from: ["musterstadt-netz:2"]
"""


def scenario_set(
    tmp_path: Path, ids: tuple[str, ...] = ("t1", "t2", "t3", "t4", "t5"), *, extra: str = ""
) -> Any:
    """One `musterstadt-netz` set: the dev scenario and the named test scenarios."""
    head = f"set: e3\noperator: {OPERATOR}\nscenarios:\n"
    body = DEV_SCENARIO + "".join(TEST_SCENARIOS[i] for i in ids) + extra
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / f"{OPERATOR}.yaml"
    path.write_text(head + body, encoding="utf-8")
    loaded = e3_sets().load_set(path)
    assert e3_sets().check_set(loaded) == []
    return loaded


def advise(scenario: Any) -> Recommendation:
    return recommend(scenario.facts, rules=RULES, concepts=APPROVED)


def judgement(score: int) -> Any:
    judge = e3_judge()
    return judge.Judgement(**{name: score for name in judge.RUBRIC}, rationale="synthetic")


def run(sets: list[Any], **kwargs: Any) -> Any:
    kwargs.setdefault("advise", advise)
    kwargs.setdefault("concepts", APPROVED)
    kwargs.setdefault("split", "test")
    adviser = kwargs.pop("advise")
    return e3().run_e3(sets, adviser, **kwargs)


# --- the metrics ----------------------------------------------------------------------------


def test_only_the_asked_split_runs(tmp_path: Path) -> None:
    seen: list[str] = []

    def counting(scenario: Any) -> Recommendation:
        seen.append(scenario.id)
        return advise(scenario)

    result = run([scenario_set(tmp_path)], advise=counting)

    assert sorted(seen) == ["t1", "t2", "t3", "t4", "t5"]
    assert sorted(c.id for c in result.cases) == ["t1", "t2", "t3", "t4", "t5"]
    assert {c.operator for c in result.cases} == {OPERATOR}


def test_the_metrics_per_operator(tmp_path: Path) -> None:
    result = run([scenario_set(tmp_path)])
    metrics = result.metrics[OPERATOR]

    assert metrics["scenarios"] == 5
    assert metrics["derived"] == 3
    assert metrics["drafted"] == 2
    assert metrics["top1_concept"] == pytest.approx(4 / 5)  # t3 wrong
    assert metrics["lbs"] == pytest.approx(1 / 3)  # t1 right; t2 provenance, t3 concept
    assert metrics["citation_validity"] == pytest.approx(1.0)  # 3 confirmed, 2 conditional
    assert metrics["question_precision"] == pytest.approx(1 / 2)  # t5's question not expected
    assert metrics["question_recall"] == pytest.approx(1.0)


def test_a_case_passes_on_concept_lbs_and_citations(tmp_path: Path) -> None:
    result = run([scenario_set(tmp_path)])

    passed = {c.id: c.passed for c in result.cases}
    assert passed == {"t1": True, "t2": False, "t3": False, "t4": True, "t5": True}
    assert all(c.error is None for c in result.cases)


def test_a_tie_is_not_a_top1_answer(tmp_path: Path) -> None:
    """`recommend` shows 2 and 8 for t6 (`ambiguous`); the advisor did not pick 2."""
    loaded = scenario_set(tmp_path, ("t1",), extra=TIE)
    assert recommend(loaded.scenarios[-1].facts, rules=RULES, concepts=APPROVED).status == (
        "ambiguous"
    )

    result = run([loaded])

    assert result.metrics[OPERATOR]["top1_concept"] == pytest.approx(1 / 2)
    assert result.metrics[OPERATOR]["lbs"] == pytest.approx(1 / 2)
    assert {c.id: c.passed for c in result.cases} == {"t1": True, "t6": False}


def test_empty_denominators_are_none(tmp_path: Path) -> None:
    no_questions = run([scenario_set(tmp_path, ("t1",))]).metrics[OPERATOR]
    assert no_questions["question_precision"] is None
    assert no_questions["question_recall"] is None

    no_lbs = run([scenario_set(tmp_path, ("t4", "t5"))]).metrics[OPERATOR]
    assert no_lbs["lbs"] is None
    assert no_lbs["top1_concept"] == pytest.approx(1.0)


def test_a_wrong_citation_is_invalid_and_fails_its_case(tmp_path: Path) -> None:
    def wrong_page(scenario: Any) -> Recommendation:
        rec = advise(scenario)
        if scenario.id != "t1":
            return rec
        cited = rec.citations[0]
        moved = cited.model_copy(update={"page": cited.page + 1})
        return rec.model_copy(update={"citations": [moved, *rec.citations[1:]]})

    result = run([scenario_set(tmp_path)], advise=wrong_page)

    assert result.metrics[OPERATOR]["citation_validity"] == pytest.approx(4 / 5)
    assert result.metrics[OPERATOR]["top1_concept"] == pytest.approx(4 / 5)
    assert {c.id: c.passed for c in result.cases}["t1"] is False


def test_a_failing_advisor_call_is_a_wrong_case_and_the_run_goes_on(tmp_path: Path) -> None:
    def broken(scenario: Any) -> Recommendation:
        if scenario.id == "t2":
            raise RuntimeError("advisor down")
        return advise(scenario)

    result = run([scenario_set(tmp_path)], advise=broken)

    cases = {c.id: c for c in result.cases}
    assert len(cases) == 5
    assert cases["t2"].passed is False
    assert cases["t2"].error and "advisor down" in cases["t2"].error
    assert result.metrics[OPERATOR]["top1_concept"] == pytest.approx(3 / 5)


def test_an_operator_without_approved_records_is_not_run(tmp_path: Path) -> None:
    """On replay or in CI the database may have no Berlin records: not 0 %, but not run."""
    ours = scenario_set(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    path = other / "leer-netz.yaml"
    path.write_text(
        "set: e3\noperator: leer-netz\nscenarios:\n"
        + (DEV_SCENARIO + TEST_SCENARIOS["t1"]).replace("musterstadt-netz", "leer-netz"),
        encoding="utf-8",
    )
    empty = e3_sets().load_set(path)
    seen: list[str] = []

    def counting(scenario: Any) -> Recommendation:
        seen.append(scenario.facts.operator_id)
        return advise(scenario)

    result = run([ours, empty], advise=counting)
    report = e3().e3_report(result, mode="replay")

    assert "leer-netz" not in seen
    assert "leer-netz" not in result.metrics
    assert {c.operator for c in result.cases} == {OPERATOR}
    assert "leer-netz" in report["not_run"]
    assert any("leer-netz" in note for note in report["notes"])


# --- the judge in the run -------------------------------------------------------------------


def test_the_judge_scores_are_averaged_per_rubric(tmp_path: Path) -> None:
    scores = {"t1": 5, "t2": 3, "t3": 3, "t4": 3, "t5": 3}
    asked: list[tuple[str, str]] = []

    def judge(scenario: Any, rec: Recommendation) -> Any:
        asked.append((scenario.id, rec.explanation))
        return judgement(scores[scenario.id])

    metrics = run([scenario_set(tmp_path)], judge=judge).metrics[OPERATOR]

    assert sorted(i for i, _ in asked) == ["t1", "t2", "t3", "t4", "t5"]
    assert all(text for _, text in asked)
    assert metrics["judge"] == {name: pytest.approx(3.4) for name in e3_judge().RUBRIC}
    assert metrics["judged"] == 5
    assert metrics["judge_errors"] == 0


def test_a_failing_judge_leaves_its_case_unjudged(tmp_path: Path) -> None:
    def judge(scenario: Any, rec: Recommendation) -> Any:
        if scenario.id == "t1":
            raise ModelError("no recorded reply")
        return judgement(4)

    metrics = run([scenario_set(tmp_path)], judge=judge).metrics[OPERATOR]

    assert metrics["judge"] == {name: pytest.approx(4.0) for name in e3_judge().RUBRIC}
    assert metrics["judged"] == 4
    assert metrics["judge_errors"] == 1
    assert metrics["top1_concept"] == pytest.approx(4 / 5)


def test_without_a_judge_there_are_no_judge_scores(tmp_path: Path) -> None:
    metrics = run([scenario_set(tmp_path)]).metrics[OPERATOR]

    assert metrics["judge"] is None
    assert metrics["judged"] == 0


# --- the report -----------------------------------------------------------------------------


def _report(tmp_path: Path, judge: Callable[..., Any] | None = None) -> dict[str, Any]:
    result = run([scenario_set(tmp_path)], judge=judge)
    report: dict[str, Any] = e3().e3_report(result, mode="replay")
    return report


def test_the_report_names_suite_split_sizes_and_cases(tmp_path: Path) -> None:
    report = _report(tmp_path)

    assert report["suite"] == "e3"
    assert report["split"] == "test"
    assert report["mode"] == "replay"
    assert report["set_sizes"] == {OPERATOR: 5}
    assert report["prompt_versions"] == []
    assert report["metrics"][OPERATOR]["top1_concept"] == pytest.approx(4 / 5)
    keys = {c["key"]: c["passed"] for c in report["cases"]}
    assert keys == {
        f"{OPERATOR}:t1": True,
        f"{OPERATOR}:t2": False,
        f"{OPERATOR}:t3": False,
        f"{OPERATOR}:t4": True,
        f"{OPERATOR}:t5": True,
    }
    json.dumps(report)  # the JSON file's content


def test_the_report_says_which_operators_answers_are_drafted(tmp_path: Path) -> None:
    report = _report(tmp_path)

    drafted = [n for n in report["notes"] if OPERATOR in n and "drafted" in n]
    assert drafted, report["notes"]


def test_the_report_names_the_judge_prompt_when_a_judge_ran(tmp_path: Path) -> None:
    report = _report(tmp_path, judge=lambda _s, _r: judgement(4))

    assert report["prompt_versions"] == [e3_judge().PROMPT_VERSION]
    assert e3_judge().PROMPT_VERSION == "e3_judge.v1"


def test_the_report_is_written_and_diffed_by_the_shared_tools(tmp_path: Path) -> None:
    report = _report(tmp_path / "sets")
    json_path, md_path = write_report(report, tmp_path / "out", now=NOW)

    assert json.loads(json_path.read_text(encoding="utf-8"))["suite"] == "e3"
    markdown = md_path.read_text(encoding="utf-8")
    for expected in (OPERATOR, "test", "drafted", "top1_concept"):
        assert expected in markdown, expected
    before = {**report, "cases": [{**c, "passed": True} for c in report["cases"]]}
    assert sorted(regressions(before, report)) == [f"{OPERATOR}:t2", f"{OPERATOR}:t3"]
