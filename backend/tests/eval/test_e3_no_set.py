"""MKC-535 item 3 (ruling A2-16-4, A2-16-8): a configured operator without a set file is
reported as "no set yet" (development agent, red first).

`e3_sets.OPERATORS` names every configured operator; NEW Netz has no set file under `eval/e3/`
until MKC-365. The E3 runner names each configured operator that none of the given sets is
for as "no set yet": not an error and not a score. Pinned:

- `run_e3(..., operators=...)`, defaulting to `e3_sets.OPERATORS`; `result.no_set` lists the
  configured operators without a set, in the configured order;
- `e3_report` carries `no_set` and one note per such operator with the words "no set yet";
- such an operator has no metrics, no set size, no cases, and is not in `not_run` or
  `not_run_counts`; the run has no error for it;
- an operator with a set but no approved record stays `not_run`, never "no set yet".

The sets are `test_e3_runner`'s synthetic `musterstadt-netz` set (and a `leer-netz` copy);
the repo's `eval/e3/` is not read, so MKC-365's NEW Netz file changes nothing here. One CLI
test shows that `mkc eval e3` (unchanged) writes the line into the JSON and the `.md`.
"""

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from mkc.cli import app
from tests.eval.test_e3_cli import RUNNER, Built, _report, replay, sessions, stored, write_sets
from tests.eval.test_e3_not_run_drafted import EMPTY, _sets
from tests.eval.test_e3_runner import OPERATOR, e3, e3_sets, run, scenario_set

__all__ = ["replay", "sessions", "stored"]

NONE_YET = "ohne-netz"


def _no_set_notes(report: dict[str, Any], operator: str) -> list[str]:
    return [n for n in report["notes"] if n.startswith(f"{operator}:") and "no set yet" in n]


def test_every_configured_operator_without_a_set_is_no_set_yet(tmp_path: Path) -> None:
    """By default the configured operators are `e3_sets.OPERATORS`; none has the synthetic set."""
    result = run([scenario_set(tmp_path)])
    report = e3().e3_report(result, mode="replay")

    configured = list(e3_sets().OPERATORS)
    assert result.no_set == configured
    assert report["no_set"] == configured
    for operator in configured:
        assert len(_no_set_notes(report, operator)) == 1, report["notes"]


def test_only_the_operators_without_a_set_in_the_configured_order(tmp_path: Path) -> None:
    operators = (NONE_YET, OPERATOR, "zweit-netz")
    result = run([scenario_set(tmp_path)], operators=operators)
    report = e3().e3_report(result, mode="replay")

    assert result.no_set == [NONE_YET, "zweit-netz"]
    assert report["no_set"] == [NONE_YET, "zweit-netz"]
    assert _no_set_notes(report, OPERATOR) == []
    assert OPERATOR in report["metrics"]


def test_a_no_set_operator_is_neither_an_error_nor_a_score(tmp_path: Path) -> None:
    result = run([scenario_set(tmp_path)], operators=(OPERATOR, NONE_YET))
    report = e3().e3_report(result, mode="replay")

    assert NONE_YET not in result.metrics and NONE_YET not in report["metrics"]
    assert NONE_YET not in report["set_sizes"]
    assert NONE_YET not in report["not_run"] and NONE_YET not in report["not_run_counts"]
    assert {c.operator for c in result.cases} == {OPERATOR}
    assert report["metrics"][OPERATOR]["errors"] == 0
    (note,) = _no_set_notes(report, NONE_YET)
    assert "not run" not in note and "drafted" not in note and "%" not in note, note


def test_a_set_without_an_approved_record_stays_not_run(tmp_path: Path) -> None:
    result = run(_sets(tmp_path), operators=(OPERATOR, EMPTY))
    report = e3().e3_report(result, mode="replay")

    assert result.no_set == [] and report["no_set"] == []
    assert report["not_run"] == [EMPTY]
    assert _no_set_notes(report, EMPTY) == []


def test_all_configured_operators_with_a_set_give_no_line(tmp_path: Path) -> None:
    result = run([scenario_set(tmp_path)], operators=(OPERATOR,))
    report = e3().e3_report(result, mode="replay")

    assert result.no_set == [] and report["no_set"] == []
    assert not [n for n in report["notes"] if "no set yet" in n]


def test_the_command_writes_the_no_set_line(
    stored: sessionmaker[Session], replay: Built, tmp_path: Path
) -> None:
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = RUNNER.invoke(
        app, ["eval", "e3", "--sets", str(sets), "--out", str(out), "--no-judge"]
    )

    assert result.exit_code == 0, result.output
    report = _report(out)
    assert report["no_set"] == list(e3_sets().OPERATORS)
    (md,) = out.glob("*-e3.md")
    text = md.read_text(encoding="utf-8")
    for operator in e3_sets().OPERATORS:
        assert f"{operator}: no set yet" in text, text
