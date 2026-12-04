"""MKC-436 item 6 (E3): a `not_run` operator's drafted count is shown (red tests, lane A,
wave 12; PR #426 note 3).

An operator with no approved record is not run and has no metrics, so today the report only
names it; SachsenNetze's drafted expected answers are invisible until it first runs. Pinned:

- `report["not_run_counts"][operator] == {"scenarios": n, "drafted": d}`, counted on the asked
  split, for every operator in `not_run`;
- the operator's note names the count with the word "drafted";
- unchanged (guards): `not_run` stays a list of names and the operator gets no `metrics`
  entry and no cases.

The fixture is `test_e3_runner`'s synthetic `musterstadt-netz` set; no model call.
"""

from pathlib import Path
from typing import Any

from tests.eval.test_e3_runner import (
    DEV_SCENARIO,
    OPERATOR,
    TEST_SCENARIOS,
    e3,
    e3_sets,
    run,
    scenario_set,
)

EMPTY = "leer-netz"


def _sets(tmp_path: Path) -> list[Any]:
    """Ours, and `leer-netz` with no approved record: on the test split two scenarios, `t1`
    (derived) and `t3` (drafted); `d1` (derived) is on the dev split."""
    ours = scenario_set(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    path = other / f"{EMPTY}.yaml"
    body = DEV_SCENARIO + TEST_SCENARIOS["t1"] + TEST_SCENARIOS["t3"]
    path.write_text(
        f"set: e3\noperator: {EMPTY}\nscenarios:\n" + body.replace(OPERATOR, EMPTY),
        encoding="utf-8",
    )
    return [ours, e3_sets().load_set(path)]


def test_a_not_run_operator_shows_its_drafted_count_on_the_split(tmp_path: Path) -> None:
    report = e3().e3_report(run(_sets(tmp_path)), mode="replay")
    assert report["not_run"] == [EMPTY]
    assert report["not_run_counts"] == {EMPTY: {"scenarios": 2, "drafted": 1}}
    (note,) = [n for n in report["notes"] if EMPTY in n]
    assert "drafted" in note and "1 of 2" in note, note


def test_the_dev_split_counts_only_its_own_scenarios(tmp_path: Path) -> None:
    report = e3().e3_report(run(_sets(tmp_path), split="dev"), mode="replay")
    assert report["not_run_counts"] == {EMPTY: {"scenarios": 1, "drafted": 0}}


def test_guard_a_not_run_operator_still_has_no_metrics_and_no_cases(tmp_path: Path) -> None:
    result = run(_sets(tmp_path))
    report = e3().e3_report(result, mode="replay")
    assert EMPTY not in result.metrics and EMPTY not in report["metrics"]
    assert {c.operator for c in result.cases} == {OPERATOR}
    assert EMPTY not in report["set_sizes"]
