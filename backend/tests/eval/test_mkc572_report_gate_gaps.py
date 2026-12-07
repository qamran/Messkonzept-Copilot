"""MKC-572.3 mutation pass: gap tests for the report writer and CI eval gate mutants the other
tests let through.

Each test names the mutants it kills (the table in the wave notes, `mut-572.3-report-gate.md`).
The report writer's Markdown (`mkc.eval.report.markdown`) is what people read, so its numbers,
labels and order are pinned here:

- R02 (floats to two places), R03 and R12 (a missing value read as `0` or hidden), R10 (a
  missing spend read as `0`);
- R05 (yes/no swapped), R06 and R07 (`not drafted` on the wrong cases), R15 (cases reordered),
  R16 (`No cases.` dropped), R17 and R18 (an empty cell read as `0`);
- R08 (the run line dropped), R11 (the per-operator set sizes dropped);
- R13 (precision and recall swapped in the field table), R14 (FP and FN swapped in the
  baseline).

The gate (`mkc.eval.gate.run_gate`): G26 (the head line of a failing run says `passed`).
"""

from datetime import datetime
from typing import Any

from mkc.eval.gate import Baseline, run_gate
from mkc.eval.report import markdown

NOW = datetime(2026, 12, 7, 18, 0)


def _report(**extra: Any) -> dict[str, Any]:
    return {
        "suite": "e1",
        "split": "test",
        "models": ["m"],
        "prompt_versions": ["p.v1"],
        "spend_eur": "0.010000",
        "set_sizes": {"gold": 2},
        "metrics": {},
        "cases": [],
        **extra,
    }


def _lines(report: dict[str, Any]) -> list[str]:
    return markdown(report, now=NOW).splitlines()


def test_a_float_metric_is_shown_to_three_places() -> None:
    """R02."""
    lines = _lines(_report(metrics={"exact_match": 0.12345}))
    assert "- **exact_match:** 0.123" in lines


def test_a_missing_metric_reads_n_a_and_is_not_hidden() -> None:
    """R03 (`n/a` read as `0`) and R12 (a None metric left out)."""
    lines = _lines(_report(metrics={"faithfulness": None, "recall": 0.5}))
    assert "- **faithfulness:** n/a" in lines
    assert "- **recall:** 0.500" in lines


def test_a_missing_spend_does_not_read_as_zero() -> None:
    """R10: E7-embed writes `spend_eur: None` when the spend is unknown."""
    lines = _lines(_report(spend_eur=None))
    spend = [line for line in lines if line.startswith("- **Spend (EUR):**")]
    assert spend and spend[0] != "- **Spend (EUR):** 0"


def test_the_run_and_the_per_operator_set_sizes_are_named() -> None:
    """R08 and R11."""
    lines = _lines(_report(run_id=7, operators={"stromnetz-berlin": {"gold": 3, "drafted": 2}}))
    assert "- **Run:** 7" in lines
    assert "- **Set sizes of stromnetz-berlin:** gold 3, drafted 2" in lines


def test_no_run_line_without_a_run() -> None:
    """The other side of R08: a report without a run names none."""
    assert not any(line.startswith("- **Run:**") for line in _lines(_report()))


def test_the_case_rows_keep_their_order_labels_and_drafted_state() -> None:
    """R05, R06, R07, R15, R18: rows in the report's order, `pass`/`fail` and `yes`/`no`,
    `not drafted` only for a case with `drafted: False`, an empty list read `none`."""
    cases = [
        {"key": "k:2", "passed": False, "misses": ["title"], "drafted": True},
        {"key": "k:1", "passed": False, "misses": [], "drafted": False},
        {"key": "k:3", "passed": True, "misses": []},
    ]
    lines = _lines(_report(cases=cases))
    rows = [line for line in lines if line.startswith("| k:")]
    assert rows == [
        "| k:2 | fail | title | yes |",
        "| k:1 | fail | not drafted | no |",
        "| k:3 | pass | none | n/a |",
    ]


def test_a_report_without_cases_says_so() -> None:
    """R16."""
    lines = _lines(_report(cases=[]))
    assert lines[lines.index("## Cases") + 2] == "No cases."


def test_an_empty_mapping_cell_reads_none() -> None:
    """R17: an empty count mapping is `none`, a filled one is spelled out."""
    cases = [
        {"key": "k:1", "passed": True, "counts": {}},
        {"key": "k:2", "passed": True, "counts": {"a": {"x": 1}, "b": 2}},
    ]
    rows = [line for line in _lines(_report(cases=cases)) if line.startswith("| k:")]
    assert rows == ["| k:1 | pass | none |", "| k:2 | pass | a x 1; b 2 |"]


def test_the_field_table_shows_precision_then_recall() -> None:
    """R13."""
    fields = {"title": {"tp": 1, "fp": 1, "fn": 3, "precision": 0.5, "recall": 0.25}}
    lines = _lines(_report(metrics={"fields": fields}))
    assert "| title | 1 | 1 | 3 | 0.500 | 0.250 |" in lines


def test_the_baseline_names_fp_and_fn_in_their_places() -> None:
    """R14."""
    baseline = {
        "method": "regex",
        "fields": {"lbs": {"tp": 1, "fp": 2, "fn": 3, "precision": 0.333, "recall": 0.25}},
    }
    lines = _lines(_report(baseline=baseline))
    assert "- **lbs:** TP 1, FP 2, FN 3, precision 0.333, recall 0.250" in lines


def test_a_failed_gate_says_failed_in_its_head_line() -> None:
    """G26: the first line of a failing run names the outcome `failed`, not `passed`."""
    baseline = Baseline(
        suite="e1-berlin-test",
        recorded="synthetic",
        metrics={"exact_match": 1.0},
        tolerance={"exact_match": 0.0},
        cases=[{"key": "k:1", "passed": True}],
    )
    report = {"metrics": {"exact_match": 0.5}, "cases": [{"key": "k:1", "passed": False}]}
    result = run_gate(
        ["backend/src/mkc/extraction/validate.py"],
        baseline=baseline,
        evaluate=lambda _client: report,
        client_for=lambda _mode: object(),
        live=False,
        max_eur=1.0,
        pr_body=None,
    )
    assert result.passed is False
    assert result.lines[0].endswith(": failed")
