"""MKC-595.14 (issue #609), success criterion 4: every run trace and eval report names the
model and prompt version it used, so evals stay comparable after a change.

Pinned interface (test agent):

- `CallTrace` gains `prompt_version: str | None = None` and `model_version: str | None = None`
  (see `test_resolution.py`); the tracer (`mkc.observability.trace.Tracer.span_model`)
  writes both into the `run_log` row's `detail` (keys `prompt_version` and `model_version`,
  beside `role` and `method`), each only when set, so a trace without them keeps today's
  `{role, method}` detail (`tests/observability/test_trace.py`). A harness run through
  `process_run` sets both on every model call (`model_version` `<role>.default` without an
  override; `prompt_version` the version of the harness's system prompt).
- `mkc eval e3` collects the judge traces' `prompt_version`s into the report itself: a stored
  override of `e3_judge` reaches the written report with no list passed in by hand.
- An eval report's `prompt_versions` lists the resolved versions of the calls it made: an
  override's `<id>.db<n>`, not the file constant. For E3: `e3_report(result, *, mode,
  models=(), spend_eur=None, prompt_versions=None)`; given, the list is written as it is
  (the CLI passes the judge traces' `prompt_version`s); None keeps today's behaviour.
  The Markdown report already prints "Prompt versions".
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.config import Settings
from mkc.db.models import RunLog
from mkc.eval.report import markdown
from mkc.harness.limits import Limits
from mkc.models.client import CallTrace, ModelClient, TraceScope
from mkc.models.types import Usage
from mkc.observability.trace import Tracer
from tests.advisor.test_rules_db import sessions
from tests.eval.test_e3_cli import stored, write_sets
from tests.eval.test_e3_judge import scores
from tests.eval.test_e3_runner import e3, judgement, run, scenario_set
from tests.harness.conftest import engine
from tests.harness.test_loop import READ, SAVE
from tests.models.fakes import ai, fake
from tests.models.test_client import Built, config
from tests.models_admin.helpers import BASE, admin, api, empty, migrate
from tests.observability.test_trace import rows as trace_rows
from tests.observability.test_traced_run import traced_run

__all__ = ["api", "engine", "sessions", "stored"]


def test_the_run_log_row_names_the_model_and_prompt_version(database_env: URL) -> None:
    migrate(database_env)
    eng = create_engine(database_env)
    trace = CallTrace(
        role="explain",
        method="chat_structured",
        mode="replay",
        model_id="openrouter:google/gemini-3.8-flash",
        latency_ms=0,
        usage=Usage(input_tokens=1, output_tokens=1, cost_eur=0.0),
        error=None,
        scope=TraceScope(run_id=7, item_id=None, step=1),
        prompt_version="ask_why.db3",
        model_version="explain.db4",
    )

    try:
        Tracer(sessionmaker(eng)).span_model(trace)
        with Session(eng) as session:
            row = session.scalars(select(RunLog).where(RunLog.run_id == 7)).one()
    finally:
        eng.dispose()
        empty(database_env)
    assert row.name == "openrouter:google/gemini-3.8-flash"
    detail: dict[str, Any] = row.detail or {}
    assert detail["prompt_version"] == "ask_why.db3"
    assert detail["model_version"] == "explain.db4"
    assert detail["role"] == "explain"


def test_the_e3_report_names_the_resolved_prompt_version(tmp_path: Path) -> None:
    result = run([scenario_set(tmp_path)], judge=lambda _s, _r: judgement(4))

    report: dict[str, Any] = e3().e3_report(
        result,
        mode="replay",
        models=["openrouter:anthropic/claude-haiku-5.5"],
        prompt_versions=["e3_judge.db5"],
    )

    assert report["prompt_versions"] == ["e3_judge.db5"]
    shown = markdown(report, now=datetime(2026, 12, 8, 12, 0))
    assert "`e3_judge.db5`" in shown
    assert "`openrouter:anthropic/claude-haiku-5.5`" in shown


def test_a_harness_run_traces_both_versions_on_every_model_call(engine: Engine) -> None:
    model = fake(ai(tool_calls=[READ]), ai(tool_calls=[SAVE]))

    run_id = traced_run(engine, Tracer(sessionmaker(engine)), model, Limits())

    calls = [r for r in trace_rows(engine, run_id) if r.kind == "model" and r.ok]
    assert calls, "the run made model calls"
    for row in calls:
        detail: dict[str, Any] = row.detail or {}
        assert detail.get("model_version") == "extract_vision.default"
        assert detail.get("prompt_version"), detail


def test_the_e3_command_writes_the_override_version_into_its_report(
    api: TestClient,
    stored: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    database_env: URL,
    tmp_path: Path,
) -> None:
    import mkc.eval.e3_judge as e3_judge
    from mkc.models.settings import SettingsStore

    changed = api.put(
        f"{BASE}/prompts/e3_judge",
        json={"text": "Judge strictly.", "reason": "stricter judge"},
        headers=admin(),
    )
    assert changed.status_code == 200, changed.text
    version = changed.json()["version"]
    call = {"id": "j", "name": e3_judge.Judgement.__name__, "args": scores(4)}
    factory = Built(fake(*[ai("", tool_calls=[call]) for _ in range(5)]))
    overrides = SettingsStore(sessionmaker(create_engine(database_env)))

    def make_client(_settings: Settings, tracers: Any) -> ModelClient:
        return ModelClient(config(), factory, tracers=tracers, overrides=overrides)

    monkeypatch.setattr("mkc.cli.make_client", make_client)
    sets, out = write_sets(tmp_path / "sets"), tmp_path / "out"

    result = CliRunner().invoke(app, ["eval", "e3", "--sets", str(sets), "--out", str(out)])

    assert result.exit_code == 0, result.output
    (path,) = out.glob("*-e3.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["prompt_versions"] == [version]
