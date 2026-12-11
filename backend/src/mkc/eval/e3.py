"""E3, the advisor evaluation (MKC-39, feature 56, design 11.4, decision 147).

`run_e3` advises every scenario of one split (`mkc.eval.e3_sets`) and scores, per operator:

- `top1_concept`: the share whose top-1 answer is the expected concept. The top-1 answer is
  the shown concept's number only when the recommendation confirms exactly one concept
  (`status == "match"`); a tie (`ambiguous`) and a conditional concept are no answer, so they
  are right only where no concept is expected. `ambiguous` and `conditional` count how many
  scenarios ended that way, so the number behind a low top-1 is visible;
- `lbs`: among the scenarios that expect an LBS code, the share whose top-1 concept shows it
  with the expected provenance. The top-1 concept shows every code the matched rows list
  (decision 329), so on a record that prints two codes either one is right: E3 does not test
  the choice between them (the advisor picks none);
- `citation_validity`: among the recommendations that show a concept (confirmed or
  conditional), the share that passes `check_citations` against the approved catalogue;
- `question_precision` and `question_recall`: over the fact keys the advisor asked and the
  ones the scenarios expect;
- `judge`: the mean score per rubric criterion (`mkc.eval.e3_judge`) over the judged cases.

The expected answer is the scenario's `truth` (the user's when there is one). An operator
without an approved record is not run (never 0 %): the report names it, with its scenarios and
drafted expected answers on the split (`not_run_counts`, MKC-436 item 6). A configured operator
(`mkc.eval.e3_sets.OPERATORS`) that none of the given sets is for has no set yet: the report
names it as "no set yet" (`no_set`), not an error and not a score (MKC-535, decision 262).
`e3_report` gives the dict that `mkc.eval.report.write_report` writes and `regressions` diffs.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from mkc.advisor.explain import CitationError, Recommendation, check_citations
from mkc.advisor.match import Concept
from mkc.eval.e3_judge import PROMPT_VERSION, RUBRIC, Judgement
from mkc.eval.e3_sets import OPERATORS, Scenario, ScenarioSet

Advise = Callable[[Scenario], Recommendation]
Judge = Callable[[Scenario, Recommendation], Judgement]


@dataclass(frozen=True)
class Case:
    """One scenario's outcome. `top1`, `lbs_right`, `citations_valid` and the question keys
    are None or empty where they do not apply (see the module text)."""

    operator: str
    id: str
    source: str
    expected: str | None
    passed: bool
    error: str | None = None
    status: str | None = None
    top1: str | None = None
    lbs_right: bool | None = None
    citations_valid: bool | None = None
    asked: tuple[str, ...] = ()
    expected_questions: tuple[str, ...] = ()
    judgement: Judgement | None = None
    judge_error: str | None = None


@dataclass(frozen=True)
class E3Result:
    split: str
    cases: list[Case]
    metrics: dict[str, dict[str, Any]]
    not_run: list[str] = field(default_factory=list)
    not_run_counts: dict[str, dict[str, int]] = field(default_factory=dict)
    """Per operator not run: its `scenarios` and `drafted` expected answers on the split."""
    judged: bool = False
    """Whether a judge was given (the report then names its prompt version)."""
    no_set: list[str] = field(default_factory=list)
    """The configured operators none of the sets is for, in the configured order."""


def _top1(rec: Recommendation) -> str | None:
    """The one confirmed concept's number; a tie or a conditional concept is no answer."""
    if rec.status == "match" and len(rec.concepts) == 1:
        return rec.concepts[0].number
    return None


def _lbs_right(rec: Recommendation, code: str, provenance: str | None) -> bool:
    """The expected code is among the codes the one confirmed concept shows, with the
    expected provenance (decision 329)."""
    if _top1(rec) is None:
        return False
    return any(m.code == code and m.provenance == provenance for m in rec.concepts[0].lbs)


def _citations_valid(rec: Recommendation, concepts: Sequence[Concept]) -> bool | None:
    if not rec.concepts and not rec.conditional:
        return None
    try:
        check_citations(rec, concepts)
    except CitationError:
        return False
    return True


def _case(
    operator: str,
    scenario: Scenario,
    advise: Advise,
    concepts: Sequence[Concept],
    judge: Judge | None,
) -> Case:
    truth = scenario.truth
    base: dict[str, Any] = {
        "operator": operator,
        "id": scenario.id,
        "source": scenario.source,
        "expected": truth.concept,
        "expected_questions": tuple(truth.questions),
    }
    try:
        rec = advise(scenario)
    except Exception as error:  # the run goes on; the case is wrong
        return Case(
            **base,
            passed=False,
            error=f"{type(error).__name__}: {error}",
            lbs_right=None if truth.lbs is None else False,
        )
    top1 = _top1(rec)
    lbs_right = (
        None if truth.lbs is None else _lbs_right(rec, truth.lbs, truth.lbs_provenance)
    )  # fmt: skip
    valid = _citations_valid(rec, concepts)
    judgement, judge_error = None, None
    if judge is not None:
        try:
            judgement = judge(scenario, rec)
        except Exception as error:  # counted; no other metric changes
            judge_error = f"{type(error).__name__}: {error}"
    return Case(
        **base,
        passed=top1 == truth.concept and lbs_right is not False and valid is not False,
        status=rec.status,
        top1=top1,
        lbs_right=lbs_right,
        citations_valid=valid,
        asked=tuple(dict.fromkeys(q.field for q in rec.questions if q.field is not None)),
        judgement=judgement,
        judge_error=judge_error,
    )


def _share(hits: int, total: int) -> float | None:
    return hits / total if total else None


def _metrics(cases: Sequence[Case], judged: bool) -> dict[str, Any]:
    with_lbs = [c for c in cases if c.lbs_right is not None]
    shown = [c for c in cases if c.citations_valid is not None]
    asked = sum(len(c.asked) for c in cases)
    expected = sum(len(c.expected_questions) for c in cases)
    hits = sum(len(set(c.asked) & set(c.expected_questions)) for c in cases)
    judgements = [c.judgement for c in cases if c.judgement is not None]
    scores = (
        {name: sum(getattr(j, name) for j in judgements) / len(judgements) for name in RUBRIC}
        if judged and judgements
        else None
    )
    return {
        "scenarios": len(cases),
        "derived": sum(c.source == "derived" for c in cases),
        "drafted": sum(c.source == "drafted" for c in cases),
        "top1_concept": _share(
            sum(c.error is None and c.top1 == c.expected for c in cases), len(cases)
        ),
        "ambiguous": sum(c.status == "ambiguous" for c in cases),
        "conditional": sum(c.status == "conditional" for c in cases),
        "lbs": _share(sum(c.lbs_right is True for c in with_lbs), len(with_lbs)),
        "citation_validity": _share(sum(c.citations_valid is True for c in shown), len(shown)),
        "question_precision": _share(hits, asked),
        "question_recall": _share(hits, expected),
        "judge": scores,
        "judged": len(judgements),
        "judge_errors": sum(c.judge_error is not None for c in cases),
        "errors": sum(c.error is not None for c in cases),
    }


def run_e3(
    sets: Sequence[ScenarioSet],
    advise: Advise,
    *,
    concepts: Sequence[Concept],
    split: str,
    judge: Judge | None = None,
    operators: Sequence[str] = OPERATORS,
) -> E3Result:
    """Advise and score the scenarios of `split`; `concepts` is the approved catalogue (every
    operator's) the citations are checked against. An operator without an approved record in
    it is not run. Each of the configured `operators` that no set is for has no set yet."""
    with_records = {c.body.operator for c in concepts}
    cases: list[Case] = []
    metrics: dict[str, dict[str, Any]] = {}
    not_run: list[str] = []
    not_run_counts: dict[str, dict[str, int]] = {}
    for scenario_set in sets:
        operator = scenario_set.operator
        if operator not in with_records:
            not_run.append(operator)
            on_split = [s for s in scenario_set.scenarios if s.split == split]
            not_run_counts[operator] = {
                "scenarios": len(on_split),
                "drafted": sum(s.source == "drafted" for s in on_split),
            }
            continue
        own = [
            _case(operator, s, advise, concepts, judge)
            for s in scenario_set.scenarios
            if s.split == split
        ]
        cases += own
        metrics[operator] = _metrics(own, judge is not None)
    with_sets = {s.operator for s in sets}
    return E3Result(
        split=split, cases=cases, metrics=metrics, not_run=not_run,
        not_run_counts=not_run_counts, judged=judge is not None,
        no_set=[operator for operator in operators if operator not in with_sets],
    )  # fmt: skip


def _notes(result: E3Result) -> list[str]:
    notes = [
        "top1_concept counts only a single confirmed concept (status match); a tie "
        "(ambiguous) or a conditional concept is no answer and is counted per operator."
    ]
    for operator, m in result.metrics.items():
        if m["drafted"]:
            notes.append(
                f"{operator}: {m['drafted']} of {m['scenarios']} expected answers are drafted "
                f"({m['derived']} derived); the second model's cross-check and the user's "
                "verification are MKC-365's."
            )
    for operator in result.not_run:
        counts = result.not_run_counts.get(operator, {"scenarios": 0, "drafted": 0})
        notes.append(
            f"{operator}: not run, the catalogue has no approved record of this operator; "
            f"{counts['drafted']} of {counts['scenarios']} expected answers on the split are "
            "drafted."
        )
    for operator in result.no_set:
        notes.append(
            f"{operator}: no set yet, no scenario set names this operator; it has no score "
            "and is no error."
        )
    return notes


def _case_row(case: Case) -> dict[str, Any]:
    return {
        "key": f"{case.operator}:{case.id}",
        "passed": case.passed,
        "source": case.source,
        "expected": case.expected,
        "top1": case.top1,
        "status": case.status,
        "error": case.error,
    }


def e3_report(
    result: E3Result,
    *,
    mode: str,
    models: Sequence[str] = (),
    spend_eur: str | None = None,
    prompt_versions: Sequence[str] | None = None,
) -> dict[str, Any]:
    """The report for `write_report` and `regressions` (JSON-serialisable). `models` and
    `spend_eur` are the judge's (the advisor makes no model call), plus the facts calls' with
    `mkc eval e3 --facts-from-text` (MKC-365.2). `prompt_versions` are the
    traced calls' resolved versions (MKC-595.14: a stored override's `e3_judge.db<n>`), written
    as given; None keeps the file version."""
    if prompt_versions is None:
        prompt_versions = [PROMPT_VERSION] if result.judged else []
    return {
        "suite": "e3",
        "split": result.split,
        "mode": mode,
        "models": list(models),
        "prompt_versions": list(prompt_versions),
        "spend_eur": spend_eur,
        "set_sizes": {operator: m["scenarios"] for operator, m in result.metrics.items()},
        "metrics": result.metrics,
        "notes": _notes(result),
        "not_run": list(result.not_run),
        "not_run_counts": {op: dict(c) for op, c in result.not_run_counts.items()},
        "no_set": list(result.no_set),
        "cases": [_case_row(c) for c in result.cases],
    }
