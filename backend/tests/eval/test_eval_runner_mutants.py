"""MKC-31 mutation pass (test agent): database tests that kill the real gaps among the
survivors in `mkc.eval.runner` and the `mkc eval` block of `mkc.cli`. Each names its
mutant(s); all pass on the code as built (`9978268`). The run is `test_eval_cli.seed`'s."""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.cli import app
from mkc.db.models import GoldItem, RunLog
from mkc.extraction.operations import DocumentOps
from tests.eval.bench import CASCADE_A, concept, key, stated
from tests.eval.test_eval_cli import bench, model, run_e1, runner, written
from tests.extraction.conftest import MemoryStore

__all__ = ["bench", "model"]


def test_a_blind_label_is_not_the_gold(
    bench: dict[str, Any], sessions: sessionmaker[Session]
) -> None:
    """U2: a verified blind label of a test key (here one that differs) never joins the gold."""
    with sessions() as session, session.begin():
        session.add(
            GoldItem(
                kind="concept",
                key=key("4.4"),
                split="test",
                blind=True,
                payload=concept("4.4", lbs=[stated(CASCADE_A)], components=[]),
                verified_by="user_test_admin",
            )
        )
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    cases = {c["key"]: c for c in written(bench["out"], "e1")["cases"]}
    assert cases[key("4.4")]["passed"] is True


def test_models_are_model_calls_only(
    bench: dict[str, Any], sessions: sessionmaker[Session]
) -> None:
    """U7: a tool row of `run_log` names no model."""
    with sessions() as session, session.begin():
        session.add(RunLog(run_id=bench["run"], kind="tool", name="read_diagram", ok=True))
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    assert written(bench["out"], "e1")["models"] == ["openrouter:vendor/extractor-x"]


def test_misses_are_listed_for_drafted_cases_only(bench: dict[str, Any]) -> None:
    """U13: a failed item has no draft to have missed fields of; it shows as not drafted."""
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    cases = {c["key"]: c for c in written(bench["out"], "e1")["cases"]}
    assert cases[key("5.1")]["misses"] == {}
    assert cases[key("7.1")]["misses"] == {"components": {"fp": 0, "fn": 1}}


def test_a_missing_pdf_is_a_note_not_a_crash(
    bench: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """U17: no PDF in the store: the report is still written, the baseline finds nothing."""
    empty = MemoryStore()
    monkeypatch.setattr("mkc.cli.make_documents", lambda settings, s: DocumentOps(s, empty))
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    assert any("not in the store" in n for n in report["notes"])
    lbs = report["baseline"]["fields"]["lbs"]
    assert (lbs["tp"], lbs["fp"]) == (0, 0)


def test_e2_set_sizes_count_gold_and_cases_apart(
    bench: dict[str, Any], sessions: sessionmaker[Session], model: Any
) -> None:
    """U11: a verified test key without a printed code is gold but no E2 case."""
    with sessions() as session, session.begin():
        row = session.query(GoldItem).filter_by(key=key("7.1"), blind=False).one()
        row.payload = concept("7.1", lbs=[])
    result = runner.invoke(
        app, ["eval", "run", "--suite", "e2", "--split", "test", "--out", str(bench["out"])]
    )
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e2")
    assert report["set_sizes"] == {"gold": 3, "cases": 2}


def test_eval_diff_refuses_an_unreadable_report(tmp_path: Path) -> None:
    """C5: a missing or broken report is exit 2 with a message, not a traceback."""
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"cases": []}), encoding="utf-8")
    anchor = runner.invoke(app, ["eval", "diff", str(good), str(good)])
    assert anchor.exit_code == 0, anchor.output
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    for other in (broken, tmp_path / "missing.json"):
        result = runner.invoke(app, ["eval", "diff", str(good), str(other)])
        assert result.exit_code == 2, result.output
        assert "report" in result.output
