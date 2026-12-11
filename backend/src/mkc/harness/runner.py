"""Run a run in the mode it was created with (MKC-20.2, decision 60).

The executor and the CLI call `execute_run`. It reads `run.mode`, picks that mode's switches,
loads a `RunMemory` when the baseline needs one, builds the default registry for that mode
(unless a test passes its own) and calls `process_run`.

A baseline attempt counts the model cost of the run's earlier attempts, read once from
`run_log` (`kind` `model`, `mode` `live` or `record`: the billed calls), against
`max_cost_eur`, so a run claimed again (a worker retry, a resume, E4's second process) can't
spend the limit once per attempt (PR #167 finding 6, decision 172, amends decision 60 (3)).
The earlier rows are always read. Steps and wall time still count from the attempt's start.
Without a `run_log` tracer among `tool_tracers` this attempt's own calls are not logged, so a
later attempt can't count them: a warning says so.
"""

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Run, RunLog
from mkc.extraction.operations import DocumentOps
from mkc.harness.baseline import RunMemory
from mkc.harness.limits import Limits, RunUsage
from mkc.harness.loop import ItemOutcome, process_run
from mkc.harness.mode import SWITCHES, HarnessMode
from mkc.harness.registry import default_registry
from mkc.harness.tools import ToolRegistry, ToolTracer
from mkc.models.client import ModelClient
from mkc.observability.trace import Tracer

log = logging.getLogger(__name__)

BILLED = ("live", "record")
"""The model modes whose calls cost money (`run_log.mode`): an earlier attempt's cost in them
counts against a baseline attempt's `max_cost_eur` (coordinator answer 14)."""


@dataclass(frozen=True)
class RunResult:
    """The outcomes of this attempt, and the baseline's memory (None in full mode)."""

    outcomes: list[ItemOutcome]
    memory: RunMemory | None


@dataclass
class _AttemptMemory(RunMemory):
    """A baseline attempt's memory whose run cost starts at the earlier attempts' cost."""

    earlier_cost: Decimal = Decimal(0)

    def usage(self) -> RunUsage:
        usage = super().usage()
        return RunUsage(usage.steps, usage.cost_eur + self.earlier_cost, usage.wall_s)


def earlier_cost(session: Session, run_id: int) -> Decimal:
    """The billed model cost (`live` and `record` rows) the run's earlier attempts logged in
    `run_log`; `replay` rows were never paid in this run."""
    cost = session.scalar(
        select(func.coalesce(func.sum(RunLog.cost_eur), 0)).where(
            RunLog.run_id == run_id, RunLog.kind == "model", RunLog.mode.in_(BILLED)
        )
    )
    return Decimal(cost or 0)


def _logs_runs(tool_tracers: tuple[ToolTracer, ...]) -> bool:
    return any(isinstance(getattr(t, "__self__", None), Tracer) for t in tool_tracers)


def execute_run(
    run_id: int,
    *,
    session: Session,
    sessions: sessionmaker[Session],
    client: ModelClient,
    limits: Limits,
    registry: ToolRegistry | None = None,
    tool_tracers: tuple[ToolTracer, ...] = (),
    documents: DocumentOps | None = None,
    **loop_kw: Any,
) -> RunResult:
    """`process_run` in the run's mode. `loop_kw` goes to `process_run` as it is. With
    `documents`, the default registry's document tools are real (`extract_text`,
    `extract_tables`, `render_region`; MKC-23, PR #215 finding 6), and `read_diagram` calls
    `documents`' vision client, else the run's `client` (MKC-26); a passed `registry` is
    used as it is."""
    mode = HarnessMode(session.scalars(select(Run.mode).where(Run.id == run_id)).one())
    session.commit()
    switches = SWITCHES[mode]
    memory = None
    if not (switches.durable_queue and switches.durable_approvals):
        loaded = RunMemory.load(session, run_id)
        memory = _AttemptMemory(
            run_id,
            todo=loaded.todo,
            operators=loaded.operators,  # decision 327
            earlier_cost=earlier_cost(session, run_id),
        )
        session.commit()
        if not _logs_runs(tool_tracers):
            log.warning(
                "run %s: no run_log tracer, so this baseline attempt's model cost is not "
                "logged and a later attempt can't count it against max_cost_eur", run_id,
            )  # fmt: skip
    if registry is None:
        if documents is not None and documents.vision is None:
            documents = documents.with_vision(client)
        approvals = None if switches.durable_approvals else memory
        registry = default_registry(
            tool_tracers, sessions=sessions, approvals=approvals, documents=documents
        )
    outcomes = process_run(
        run_id,
        session=session,
        client=client,
        registry=registry,
        limits=limits,
        switches=switches,
        memory=memory,
        **loop_kw,
    )
    return RunResult(outcomes, memory)
