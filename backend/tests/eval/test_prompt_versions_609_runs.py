"""MKC-595.14 (issue #609) criterion 4, review FAIL of PR #611 (finding 1, E1 and E9): a report
of a stored run lists every prompt version the run's model calls sent.

The harness sends its system prompt `extract_system` on every model call and traces its
resolved version into the `run_log` row's `detail` (`prompt_version`, decision 287 (3)). An
E1 or E9 report reads a stored run (no model call), so its `prompt_versions` must name that
version too, not only the `read_diagram` versions its tool results carry: a stored edit shows
as `extract_system.db<n>`, the file default as `extract_system.v1`.

The first test is a guard (green before the fix): a harness run with a stored edit of
`extract_system` writes `extract_system.db<n>` into its `run_log` rows, so the seeded rows of
the red tests are what a real run writes.
"""

from typing import Any

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import RunLog
from mkc.harness.limits import Limits
from mkc.harness.loop import process_run
from mkc.models.client import ModelClient
from mkc.models.settings import StoredVersion
from mkc.observability.trace import Tracer
from tests.eval.test_eval_cli import bench as bench  # a fixture
from tests.eval.test_eval_cli import run_e1, written
from tests.eval.test_eval_runner import run_suite
from tests.harness.conftest import make_run
from tests.harness.test_loop import READ, SAVE, Tools, config
from tests.models.fakes import ai, fake
from tests.models.test_client import Built
from tests.models_admin.test_call_sites import EveryPromptEdited

STORED = "extract_system.db7"  # row 7 of `EveryPromptEdited`
DEFAULT = "extract_system.v1"


class SystemPromptEdited(EveryPromptEdited):
    """A `SettingsStore` stand-in: only the harness's system prompt has a stored edit."""

    def latest(self, kind: str, key: str) -> StoredVersion | None:
        return super().latest(kind, key) if key == "extract_system" else None


def test_guard_a_harness_run_traces_the_stored_system_prompt_version(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued")
    tracer = Tracer(sessionmaker(engine))
    store: Any = SystemPromptEdited()
    model = fake(ai(tool_calls=[READ]), ai(tool_calls=[SAVE]))
    client = ModelClient(config(), Built(model), tracers=[tracer.span_model], overrides=store)
    with Session(engine) as session:
        process_run(run_id, session=session, client=client, limits=Limits(),
                    registry=Tools().registry(), sleep=lambda _s: False)  # fmt: skip
    with Session(engine) as session:
        rows = session.scalars(
            select(RunLog).where(RunLog.run_id == run_id, RunLog.kind == "model")
        )
        versions = {(r.detail or {}).get("prompt_version") for r in rows}
    assert versions == {STORED}


def _trace_system_prompt(sessions: sessionmaker[Session], run_id: int, version: str) -> None:
    """Give every model row of the seeded run the detail a harness call writes."""
    with sessions.begin() as session:
        session.execute(
            update(RunLog)
            .where(RunLog.run_id == run_id, RunLog.kind == "model")
            .values(detail={"role": "extract_vision", "method": "chat_with_tools",
                            "prompt_version": version, "model_version": "extract_vision.default"})
        )  # fmt: skip


@pytest.mark.parametrize("version", [STORED, DEFAULT])
def test_the_e1_report_names_the_system_prompt_version_of_the_run(
    bench: dict[str, Any], sessions: sessionmaker[Session], version: str
) -> None:
    _trace_system_prompt(sessions, bench["run"], version)

    result = run_e1(bench)

    assert result.exit_code == 0, result.output
    versions = written(bench["out"], "e1")["prompt_versions"]
    assert version in versions, versions
    assert "read_diagram.v1" in versions, versions  # the tool results' version stays


def test_the_e9_report_names_the_system_prompt_version_of_the_run(
    bench: dict[str, Any], sessions: sessionmaker[Session]
) -> None:
    _trace_system_prompt(sessions, bench["run"], STORED)

    result = run_suite(bench, "e9", "--run", str(bench["run"]))

    assert result.exit_code == 0, result.output
    versions = written(bench["out"], "e9")["prompt_versions"]
    assert STORED in versions, versions
    assert "read_diagram.v1" in versions, versions
