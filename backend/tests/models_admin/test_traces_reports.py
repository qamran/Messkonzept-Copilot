"""MKC-595.14 (issue #609), success criterion 4: every run trace and eval report names the
model and prompt version it used, so evals stay comparable after a change.

Pinned interface (test agent):

- `CallTrace` gains `prompt_version: str | None = None` and `model_version: str | None = None`
  (see `test_resolution.py`); the tracer (`mkc.observability.trace.Tracer.span_model`)
  writes both into the `run_log` row's `detail` (keys `prompt_version` and `model_version`,
  beside `role` and `method`).
- An eval report's `prompt_versions` lists the resolved versions of the calls it made: an
  override's `<id>.db<n>`, not the file constant. For E3: `e3_report(result, *, mode,
  models=(), spend_eur=None, prompt_versions=None)`; given, the list is written as it is
  (the CLI passes the judge traces' `prompt_version`s); None keeps today's behaviour.
  The Markdown report already prints "Prompt versions".
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import RunLog
from mkc.eval.report import markdown
from mkc.models.client import CallTrace, TraceScope
from mkc.models.types import Usage
from mkc.observability.trace import Tracer
from tests.eval.test_e3_runner import e3, judgement, run, scenario_set
from tests.models_admin.helpers import migrate


def test_the_run_log_row_names_the_model_and_prompt_version(database_env: URL) -> None:
    migrate(database_env)
    engine = create_engine(database_env)
    sessions = sessionmaker(engine)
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

    Tracer(sessions).span_model(trace)

    with Session(engine) as session:
        row = session.scalars(select(RunLog).where(RunLog.run_id == 7)).one()
    engine.dispose()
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
