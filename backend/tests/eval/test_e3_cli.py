"""MKC-39 (feature 56, coordinator ruling 4): `mkc eval e3`, over the test database.

Pinned interface (one appended block in `mkc/cli.py`, like `mkc eval e8`):

- `mkc eval e3 [--split test|dev] [--sets <folder>] [--out <folder>] [--no-judge]`. The split
  defaults to `test` (the reported side); `--sets` defaults to `mkc.eval.e3_sets.SETS_DIR` and
  holds one `<operator>.yaml` per operator (every `*.yaml` in it is read); `--out` defaults to
  the repo's `eval/reports/`.
- The sets are checked (`check_set`) before anything else; a problem exits 2 with `sets:` and
  the problems, before the database or a model is touched.
- The advisor is `recommend` over the environment's rule table and approved catalogue (the
  `DATABASE_URL` database); citations are checked against that catalogue. The judge is
  `mkc.eval.e3_judge.judge` over `make_client(settings, ...)` (so `MKC_MODEL_MODE=replay`
  replays it); `--no-judge` skips it. A judge call that fails (a replay miss) is counted in
  `judge_errors`, and the report is still written.
- The report is written with `write_report` (`<ddMMyyyyHHmmss>-e3.json` and `.md`); the command
  prints a line naming `e3` and both paths.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.advisor.rules import sync_rules, verify_rule
from mkc.cli import app
from mkc.config import Settings
from mkc.models.client import ModelClient
from mkc.models.replay import ReplayStore
from tests.advisor.scenarios import OPERATOR, R_HEAT_PUMP, RULES, VERIFIED_AT, VERIFIER, rule
from tests.advisor.test_rules_db import add_catalogue, body_of, sessions
from tests.eval.test_e3_runner import DEV_SCENARIO, TEST_SCENARIOS
from tests.models.fakes import fake
from tests.models.test_client import Built, config

__all__ = ["sessions"]

RUNNER = CliRunner()


def write_sets(folder: Path, body: str | None = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    scenarios = body if body is not None else DEV_SCENARIO + "".join(TEST_SCENARIOS.values())
    text = f"set: e3\noperator: {OPERATOR}\nscenarios:\n" + scenarios
    (folder / f"{OPERATOR}.yaml").write_text(text, encoding="utf-8")
    return folder


def _report(out: Path) -> dict[str, Any]:
    (path,) = out.glob("*-e3.json")
    report: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return report


@pytest.fixture
def stored(sessions: sessionmaker[Session]) -> sessionmaker[Session]:
    """The synthetic catalogue approved and its rules in the rule table. A sync never stores a
    human-verified row, so the heat-pump row is stored for review and then verified."""
    add_catalogue(sessions)
    pending = rule(
        R_HEAT_PUMP.id,
        R_HEAT_PUMP.model_dump()["when"],
        list(R_HEAT_PUMP.lbs),
        R_HEAT_PUMP.model_dump()["concept"],
        status="needs_review",
    )
    with sessions.begin() as session:
        sync_rules(session, [r for r in RULES if r.id != R_HEAT_PUMP.id] + [pending])
        verify_rule(session, R_HEAT_PUMP.id, body_of(pending), VERIFIER, VERIFIED_AT)
    return sessions


@pytest.fixture
def replay(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Built:
    """`make_client` gives a replayer over an empty store; its factory must never be called."""
    factory = Built(fake())
    store = ReplayStore(tmp_path / "replay")

    def make_client(_settings: Settings, tracers: Any) -> ModelClient:
        return ModelClient(config(), factory, mode="replay", store=store, tracers=tracers)

    monkeypatch.setattr("mkc.cli.make_client", make_client)
    monkeypatch.setenv("MKC_MODEL_MODE", "replay")
    return factory


def test_the_command_reports_the_test_split(
    stored: sessionmaker[Session], replay: Built, tmp_path: Path
) -> None:
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = RUNNER.invoke(
        app, ["eval", "e3", "--sets", str(sets), "--out", str(out), "--no-judge"]
    )

    assert result.exit_code == 0, result.output
    assert "e3" in result.output
    report = _report(out)
    assert report["suite"] == "e3"
    assert report["split"] == "test"
    assert report["set_sizes"] == {OPERATOR: 5}
    metrics = report["metrics"][OPERATOR]
    assert metrics["top1_concept"] == pytest.approx(4 / 5)
    assert metrics["lbs"] == pytest.approx(1 / 3)
    assert metrics["citation_validity"] == pytest.approx(1.0)
    assert metrics["judge"] is None
    assert len(list(out.glob("*-e3.md"))) == 1
    assert replay.calls == []


def test_the_dev_split_on_request(
    stored: sessionmaker[Session], replay: Built, tmp_path: Path
) -> None:
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = RUNNER.invoke(
        app,
        ["eval", "e3", "--split", "dev", "--sets", str(sets), "--out", str(out), "--no-judge"],
    )

    assert result.exit_code == 0, result.output
    report = _report(out)
    assert report["split"] == "dev"
    assert [c["key"] for c in report["cases"]] == [f"{OPERATOR}:d1"]


def test_a_judge_without_a_recording_is_counted_and_the_report_written(
    stored: sessionmaker[Session], replay: Built, tmp_path: Path
) -> None:
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = RUNNER.invoke(app, ["eval", "e3", "--sets", str(sets), "--out", str(out)])

    assert result.exit_code == 0, result.output
    metrics = _report(out)["metrics"][OPERATOR]
    assert metrics["judged"] == 0
    assert metrics["judge_errors"] == 5
    assert metrics["top1_concept"] == pytest.approx(4 / 5)
    assert replay.calls == []


def test_a_bad_set_stops_before_the_database(tmp_path: Path) -> None:
    """No database fixture here: the check must come first."""
    sets = write_sets(tmp_path / "sets", DEV_SCENARIO)  # no test scenario

    result = RUNNER.invoke(
        app, ["eval", "e3", "--sets", str(sets), "--out", str(tmp_path / "out"), "--no-judge"]
    )

    assert result.exit_code == 2, result.output
    assert "sets:" in result.output
    assert not (tmp_path / "out").exists()
