"""E4, harness vs baseline (MKC-32, feature 47, design section 12, decisions 60 and 143-145).

`run_e4` runs the same items once per fault plan and harness mode: each arm in each mode is
its own run. A plan's fault fires in the first process; an injected kill ends that process
and the run is processed once more without a fault (full resumes from its checkpoints,
baseline starts from zero). Nothing is assumed: every number is read after the arm.

- `steps`: the model calls that reached the client (`run_log`, every process, the billed
  in-flight call lost in a kill included) plus the injected malformed replies.
- `cost_eur`: the cost of those calls (`run_log`).
- `completed`: the run's items that have a draft (`draft_saved` or later, not `rejected`).
- `repeated_side_effects`: measured the same way in both modes, from `run_log`: the ok
  `save_draft` calls beyond the first per item (`repeated_saves`) plus the ok
  `enqueue_approval` operations beyond the first per item (`repeated_enqueues`). `saves` and
  `enqueues` are all of them: a full arm has one enqueue per item, so a tracing change that
  lost them can't make `repeated_enqueues` 0 unnoticed (MKC-436 item 1).
- `repeated_stored`: what is kept beyond one per key. Full: the `draft` and `approval` rows
  of the run's keys (0 by the unique key). Baseline: the extra entries of the last process's
  `RunMemory.approvals`.
- `recovery_s`: from the moment the fault fired until the next model reply arrived (a tool
  timeout, a 429, a malformed reply) or, after a kill, until the run's last process ended.
- `wall_s`: the time inside `execute_run`, every process.

An arm whose `execute_run` raises an error other than `InjectedKill` ends E4 there: its lease
is released, it is named in `failed` (and fails its case), the arms finished before it keep
their numbers, the arms after it are not started (`not_run`), and the report is still
returned (MKC-436 item 2, decision 171). A `BaseException` such as Ctrl-C still ends E4.

Each run is created leased to this process, so a worker on the same database can't take it
and run it without the fault plan (PR #167 finding 5). All arms share the items' record
keys: run E4 on a database of its own (runbook).

With `langgraph=True` (MKC-55, decisions 246-247) every plan also runs a third arm, the item
loop ported to LangGraph (`mkc.eval.e4_langgraph`), with full mode's tools and durable
queue; its run is stored with mode `full` and reported as `langgraph`. One in-memory
LangGraph saver serves both processes of that arm, so its resume after a simulated kill
comes from the checkpoints the first process wrote (a real process death would lose them).
`report["loops"]` names the arms the run plans; an arm left out is also in `not_run`.

A run stopped by a limit (`run_state` `stopped`) never passes its case, whose `note` names
the stop reason, and no overhead is computed from a stopped no-fault run (standing rule 13).
"""

import csv
import io
import os
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Approval, Draft, Item, Run, RunLog
from mkc.eval import e4_langgraph
from mkc.eval.report import report_files, write_files
from mkc.extraction.operations import DocumentOps
from mkc.harness.baseline import RunMemory
from mkc.harness.faults import FaultInjector, FaultPlan, InjectedKill
from mkc.harness.limits import Limits
from mkc.harness.mode import SWITCHES, HarnessMode
from mkc.harness.runner import execute_run
from mkc.harness.start import ItemSpec
from mkc.harness.states import ItemState, RunState
from mkc.models.client import CallTrace, ModelClient
from mkc.models.types import ModelReply, ToolCall
from mkc.observability.trace import Tracer
from mkc.worker.lease import release_lease

NO_FAULTS = "no_faults"
"""The plan every E4 run needs: the overhead is measured on it."""

LANGGRAPH = "langgraph"
"""The third arm's name in the report (MKC-55): the item loop as a LangGraph graph."""

LOOPS: Mapping[str, str] = {
    HarnessMode.FULL.value: "the harness loop (full mode)",
    HarnessMode.BASELINE.value: "the simple loop (baseline mode)",
    LANGGRAPH: "the LangGraph graph (MKC-55, the item loop ported to LangGraph)",
}
"""Each arm's name in the report (`report["loops"]`), in the order the arms run."""

CHART_COLUMNS: tuple[str, ...] = (
    "arm",
    "mode",
    "completion_rate",
    "cost_eur",
    "steps",
    "wall_s",
    "repeated_side_effects",
    "recovery_s",
    "attempts",
    "faults_injected",
)
"""The chart data's columns, one row per arm and mode (README-ready)."""

MAX_PROCESSES = 2
"""A fault fires once: the faulted process, and one more after a kill."""

BILLED = ("live", "record")
"""The model modes in which a call costs money (`run_log.mode`)."""

_DRAFTED = (ItemState.DRAFT_SAVED, ItemState.PENDING_APPROVAL, ItemState.APPROVED,
            ItemState.COMMITTED)  # fmt: skip
_KILLS = ("kill_at_turn", "kill_during_approval")

MakeClient = Callable[[Sequence[Any]], ModelClient]


class _TimedInjector(FaultInjector):
    """A `FaultInjector` that notes when its first fault fired (`time.perf_counter`)."""

    def __init__(self, plan: FaultPlan) -> None:
        super().__init__(plan)
        self.fired_at: float | None = None

    def _note(self, before: int) -> None:
        if self.fired_at is None and len(self.fired) > before:
            self.fired_at = time.perf_counter()

    def model(self, fn: Callable[[], ModelReply]) -> Callable[[], ModelReply]:
        inner = super().model(fn)

        def attempt() -> ModelReply:
            before = len(self.fired)
            try:
                return inner()
            finally:
                self._note(before)

        return attempt

    def tool(self, call: ToolCall) -> Any:
        before = len(self.fired)
        try:
            return super().tool(call)
        finally:
            self._note(before)

    def item_ended(self, outcome: Any) -> None:
        before = len(self.fired)
        try:
            super().item_ended(outcome)
        finally:
            self._note(before)


class _Meter:
    """A model trace hook: when each reply (or error) arrived, in which mode, from which
    model, with which prompt version (MKC-595.14)."""

    def __init__(self) -> None:
        self.times: list[float] = []
        self.modes: set[str] = set()
        self.models: set[str] = set()
        self.prompt_versions: set[str] = set()

    def __call__(self, trace: CallTrace) -> None:
        self.times.append(time.perf_counter())
        self.modes.add(trace.mode)
        self.models.add(trace.model_id)
        if trace.prompt_version:
            self.prompt_versions.add(trace.prompt_version)


def run_e4(
    *,
    sessions: sessionmaker[Session],
    make_client: MakeClient,
    items: Sequence[ItemSpec],
    plans: Mapping[str, FaultPlan],
    limits: Limits,
    model_mode: str | None = None,
    notes: Sequence[str] = (),
    max_eur: float | None = None,
    langgraph: bool = False,
    documents: DocumentOps | None = None,
) -> dict[str, Any]:
    """Run every plan in `full` and `baseline` (and, with `langgraph`, in the LangGraph arm)
    and return the report (plain JSON values).

    `make_client(tracers)` builds the model client of one process; the runner passes its
    `run_log` tracer and its meter. `model_mode` is read from the calls unless the caller
    names it (a scripted model reports `live`; its report must say `scripted`, and then no
    spend is reported). `notes` are added to the report's notes.

    The no-fault arm runs first. With `max_eur`, no arm starts once the arms so far have cost
    that much (their `cost_eur`, whatever the model mode); the arms not run are named in
    `not_run`, and without both no-fault arms the overhead is None. An arm that fails with an
    `Exception` other than `InjectedKill` is named in `failed`; no arm starts after it.
    With `langgraph` and no LangGraph installed, `LangGraphMissing` is raised before any
    run.

    `documents` gives the harness arms the real item tools for each item's document, read
    from the blob store by its hash (decision 340); None: the CLI's `make_documents` on the
    settings, the store `mkc run` uses."""
    if NO_FAULTS not in plans:
        raise ValueError(f"E4 needs the plan {NO_FAULTS!r}: the overhead is measured on it")
    if not items:
        raise ValueError("E4 needs at least one item")
    if max_eur is not None and max_eur <= 0:
        raise ValueError("max_eur must be above 0")
    if langgraph:
        e4_langgraph.require_langgraph()  # before any run
    loops = [m.value for m in HarnessMode] + ([LANGGRAPH] if langgraph else [])
    if documents is None:
        documents = _settings_documents(sessions)
    tracer, meter = Tracer(sessions), _Meter()
    arms: dict[str, dict[str, dict[str, Any]]] = {}
    not_run: list[str] = []
    failed: list[dict[str, Any]] = []
    spent = 0.0
    for name, plan in {NO_FAULTS: plans[NO_FAULTS], **plans}.items():
        for loop in loops:
            key = f"{name}:{loop}"
            if failed or (max_eur is not None and spent >= max_eur):
                not_run.append(key)
                continue
            try:
                arm = _run_arm(sessions, make_client, items, plan, loop, limits, tracer, meter,
                               documents)  # fmt: skip
            except _ArmFailed as failure:  # an InjectedKill never gets here: _run_arm handles it
                error, cost = failure.error, _spent(sessions, failure.run_id)
                failed.append({"arm": key, "error": f"{type(error).__name__}: {error}",
                               "run_id": failure.run_id, "cost_eur": cost})  # fmt: skip
                spent = round(spent + (cost or 0.0), 6)
                continue
            arms.setdefault(name, {})[loop] = arm
            spent = round(spent + arm["cost_eur"], 6)
    planned = {name: len(plan.model_dump(exclude_none=True)) for name, plan in plans.items()}
    cases = [
        _case(name, mode, arm, len(items), planned[name])
        for name, modes in arms.items()
        for mode, arm in modes.items()
    ]
    cases += [_failed_case(f) for f in failed]
    overhead: dict[str, Any] = {"time_s": None, "cost_eur": None, "steps": None}
    pair = [arms.get(NO_FAULTS, {}).get(mode.value) for mode in HarnessMode]
    if all(a is not None and a["run_state"] != RunState.STOPPED for a in pair):
        full, base = (arms[NO_FAULTS][mode.value] for mode in HarnessMode)  # both finished
        overhead = {
            "time_s": round(full["wall_s"] - base["wall_s"], 6),
            "cost_eur": round(full["cost_eur"] - base["cost_eur"], 6),
            "steps": full["steps"] - base["steps"],
        }
    mode_label = model_mode or "+".join(sorted(meter.modes)) or "none"
    total = spent
    limit_note = [
        f"failed: {f['arm']} ({f['error']}); its model calls cost EUR {f['cost_eur']}; no arm "
        "was started after it."
        for f in failed
    ]
    if not_run:
        why = f"max_eur {max_eur}: stopped after EUR {spent:.6f}"
        why = "after the failed arm" if failed else why
        limit_note.append(f"{why}; not run: {', '.join(not_run)}.")
    billed = model_mode is None and bool(meter.modes & set(BILLED))
    return {
        "suite": "e4",
        "split": "n/a",
        "models": sorted(meter.models) or ["none"],
        "prompt_versions": sorted(meter.prompt_versions),
        "model_mode": mode_label,
        "spend_eur": total if billed else 0.0,
        "set_sizes": {"items": len(items), "plans": len(plans), "runs": len(cases)},
        "max_eur": max_eur,
        "not_run": not_run,
        "failed": failed,
        "notes": [
            *_NOTES,
            _loops_note(loops),
            *(_LANGGRAPH_NOTES if langgraph else ()),
            *limit_note,
            *notes,
        ],
        "metrics": {f"overhead_{key}": value for key, value in overhead.items()},
        "overhead": overhead,
        "loops": {loop: LOOPS[loop] for loop in loops},
        "arms": arms,
        "cases": cases,
        "chart": [
            {"arm": name, "mode": mode, **{c: arm[c] for c in CHART_COLUMNS[2:]}}
            for name, modes in arms.items()
            for mode, arm in modes.items()
        ],
    }


_NOTES = (
    "Each arm runs the same items in its own run, once in full and once in baseline mode; "
    "an injected kill ends the process and the run is processed once more without a fault.",
    "steps: the model calls that reached the client in every process (the billed call lost "
    "in a kill included) plus the injected malformed replies; cost_eur: the cost of those "
    "calls.",
    "repeated_side_effects: measured from run_log in both modes: the ok save_draft calls "
    "and the ok enqueue_approval operations beyond the first per item.",
    "recovery_s: from the fault to the next model reply or, after a kill, to the end of the "
    "run's last process. overhead: the no-fault arm, full minus baseline, only when both runs "
    "finished.",
    "A run stopped by a limit (run_state stopped) never passes its case; its note names the "
    "stop reason.",
)

_LANGGRAPH_NOTES = (
    "langgraph: the item loop ported to LangGraph (mkc.eval.e4_langgraph), with the same "
    "prompts, item tools, limits and model client; its checkpoints are LangGraph's, kept by "
    "an in-memory saver.",
    "Limit of the langgraph arm: its in-memory saver is kept across the simulated kill (one "
    "Python process), so the resume continues from the first process's checkpoints; a real "
    "process death would lose an in-memory saver, and a durable (Postgres) saver would need "
    "its own tables.",
)


def _loops_note(loops: Sequence[str]) -> str:
    return "loops: " + "; ".join(f"{loop} = {LOOPS[loop]}" for loop in loops) + "."


def _case(name: str, mode: str, arm: dict[str, Any], n_items: int, planned: int) -> dict[str, Any]:
    """Pass: the run finished (not stopped by a limit), every item has its draft, nothing
    was repeated, and every planned fault fired. A stopped run's note names its reason."""
    stopped = arm["run_state"] == RunState.STOPPED
    passed = (
        not stopped
        and arm["completed"] == n_items
        and arm["repeated_side_effects"] == 0
        and arm["faults_injected"] == planned
    )
    shown = ("completed", "steps", "cost_eur", "wall_s", "attempts", "repeated_side_effects",
             "recovery_s")  # fmt: skip
    note = f"run stopped: {arm['stop_reason']}; not scored as finished" if stopped else ""
    row = {"key": f"{name}:{mode}", "passed": passed, **{k: arm[k] for k in shown}}
    return {**row, "cost_eur": f"{arm['cost_eur']:.6f}", "note": note}  # every digit kept


class _ArmFailed(Exception):
    """An arm's run raised an error other than `InjectedKill`; its lease is released."""

    def __init__(self, run_id: int | None, error: Exception) -> None:
        super().__init__(str(error))
        self.run_id, self.error = run_id, error


def _spent(sessions: sessionmaker[Session], run_id: int | None) -> float | None:
    """The model cost a failed arm's run logged (None when it can't be read)."""
    if run_id is None:
        return 0.0
    try:
        with sessions() as session:
            cost = session.scalar(
                select(func.coalesce(func.sum(RunLog.cost_eur), 0)).where(
                    RunLog.run_id == run_id, RunLog.kind == "model"
                )
            )
    except Exception:  # the database may be what failed
        return None
    return round(float(cost or 0), 6)


def _failed_case(failed: Mapping[str, Any]) -> dict[str, Any]:
    """The case of an arm that raised: failed, with the error as its note."""
    return {"key": failed["arm"], "passed": False, "note": f"arm failed: {failed['error']}"}


def _create_run(
    sessions: sessionmaker[Session], mode: HarnessMode, items: Sequence[ItemSpec], owner: str,
    lease_s: float,
) -> int:  # fmt: skip
    """The run, leased to `owner`, and its queued items, in one transaction."""
    with sessions.begin() as session:
        run = Run(
            state=RunState.RUNNING.value, mode=mode.value, lease_owner=owner,
            lease_expires_at=func.now() + func.make_interval(0, 0, 0, 0, 0, 0, lease_s),
        )  # fmt: skip
        session.add(run)
        session.flush()
        session.add_all(
            Item(run_id=run.id, concept_key=s.concept_key, document_hash=s.document_hash,
                 task=s.task, state=ItemState.QUEUED.value)
            for s in items
        )  # fmt: skip
        return run.id


def _run_arm(
    sessions: sessionmaker[Session],
    make_client: MakeClient,
    items: Sequence[ItemSpec],
    plan: FaultPlan,
    loop: str,
    limits: Limits,
    tracer: Tracer,
    meter: _Meter,
    documents: DocumentOps | None = None,
) -> dict[str, Any]:
    owner = f"e4-{os.getpid()}"
    mode = HarnessMode.FULL if loop == LANGGRAPH else HarnessMode(loop)
    try:
        client = make_client([tracer.span_model, meter])  # a bad setup leaves no run behind
        run_id = _create_run(sessions, mode, items, owner, MAX_PROCESSES * limits.max_wall_s + 600)
    except Exception as error:
        raise _ArmFailed(None, error) from error
    execute = (_graph_executor(tracer) if loop == LANGGRAPH
               else _harness_executor(tracer, documents))  # fmt: skip
    try:
        return _process_arm(sessions, make_client, items, plan, mode, limits, tracer, meter,
                            client, run_id, owner, execute)  # fmt: skip
    except Exception as error:  # the lease is released already
        raise _ArmFailed(run_id, error) from error


def _process_arm(
    sessions: sessionmaker[Session],
    make_client: MakeClient,
    items: Sequence[ItemSpec],
    plan: FaultPlan,
    mode: HarnessMode,
    limits: Limits,
    tracer: Tracer,
    meter: _Meter,
    client: ModelClient,
    run_id: int,
    owner: str,
    execute: "_Execute",
) -> dict[str, Any]:
    fired: list[str] = []
    fired_at: float | None = None
    memory: RunMemory | None = None
    wall, attempts, end = 0.0, 0, time.perf_counter()
    injector = _TimedInjector(plan)
    try:
        while attempts < MAX_PROCESSES:
            attempts += 1
            killed, start = False, time.perf_counter()
            try:
                with sessions() as session:
                    memory = execute(run_id, session, sessions, client, limits, injector)
            except InjectedKill:
                killed = True  # the process is gone, and a baseline's memory with it
            end = time.perf_counter()
            wall += end - start
            fired += injector.fired
            fired_at = fired_at if fired_at is not None else injector.fired_at
            if not killed:
                break
            injector, memory = _TimedInjector(FaultPlan()), None
            client = make_client([tracer.span_model, meter])  # a new process, a new client
    finally:
        with sessions.begin() as session:
            release_lease(session, run_id, owner=owner)
    with sessions() as session:
        counts = _counts(session, run_id, mode, memory)
    recovery = None
    if fired_at is not None:
        later = [t for t in meter.times if t > fired_at]
        after_kill = any(name in _KILLS for name in fired)
        recovery = round((end if after_kill or not later else later[0]) - fired_at, 6)
    return {
        "run_id": run_id,
        **counts,
        "completion_rate": counts["completed"] / len(items),
        "steps": counts["model_calls"] + fired.count("malformed_at"),
        "wall_s": round(wall, 6),
        "attempts": attempts,
        "faults_injected": len(fired),
        "faults": fired,
        "recovery_s": recovery,
    }


_Execute = Callable[
    [int, Session, sessionmaker[Session], ModelClient, Limits, FaultInjector], RunMemory | None
]
"""One process of an arm: runs the run, returns the baseline's memory (else None)."""


def _settings_documents(sessions: sessionmaker[Session]) -> DocumentOps:
    """The document operations `mkc run` uses: Storage when configured, else the local cache
    (decision 340). Imported here: `mkc.cli` imports this module inside its command."""
    from mkc import cli
    from mkc.config import get_settings

    return cli.make_documents(get_settings(), sessions)


def _harness_executor(tracer: Tracer, documents: DocumentOps | None = None) -> _Execute:
    def execute(
        run_id: int, session: Session, sessions: sessionmaker[Session], client: ModelClient,
        limits: Limits, faults: FaultInjector,
    ) -> RunMemory | None:  # fmt: skip
        return execute_run(run_id, session=session, sessions=sessions, client=client,
                           limits=limits, tool_tracers=(tracer.span_tool,),
                           faults=faults, documents=documents).memory  # fmt: skip

    return execute


def _graph_executor(tracer: Tracer) -> _Execute:
    """The LangGraph arm: one in-memory saver for every process of the arm (ruling A-55-9)."""
    saver = e4_langgraph.require_langgraph().memory.InMemorySaver()

    def execute(
        run_id: int, session: Session, sessions: sessionmaker[Session], client: ModelClient,
        limits: Limits, faults: FaultInjector,
    ) -> RunMemory | None:  # fmt: skip
        e4_langgraph.execute_run_graph(run_id, session=session, sessions=sessions,
                                       client=client, limits=limits, checkpointer=saver,
                                       tool_tracers=(tracer.span_tool,), faults=faults)  # fmt: skip
        return None

    return execute


def _extra(counts: Sequence[int]) -> int:
    return sum(n - 1 for n in counts if n > 1)


def _counts(
    session: Session, run_id: int, mode: HarnessMode, memory: RunMemory | None
) -> dict[str, Any]:
    """What the arm left behind: item states, `run_log`, and the rows of the run's keys."""
    run = session.get_one(Run, run_id)
    rows = session.execute(
        select(Item.state, Item.document_hash, Item.concept_key).where(Item.run_id == run_id)
    ).all()
    calls, cost = session.execute(
        select(func.count(RunLog.id), func.coalesce(func.sum(RunLog.cost_eur), 0)).where(
            RunLog.run_id == run_id, RunLog.kind == "model"
        )
    ).one()
    saves = session.scalars(
        select(func.count(RunLog.id))
        .where(RunLog.run_id == run_id, RunLog.kind == "tool", RunLog.name == "save_draft",
               RunLog.ok.is_(True))
        .group_by(RunLog.item_id)
    ).all()  # fmt: skip
    enqueues = session.scalars(
        select(func.count(RunLog.id))
        .where(RunLog.run_id == run_id, RunLog.kind == "tool",
               RunLog.name == "enqueue_approval", RunLog.ok.is_(True))
        .group_by(RunLog.item_id)
    ).all()  # fmt: skip
    repeated_saves, repeated_enqueues = _extra(saves), _extra(enqueues)
    if SWITCHES[mode].durable_approvals:
        keys = [(r.document_hash, r.concept_key) for r in rows]
        own = tuple_(Draft.document_hash, Draft.concept_key).in_(keys)
        drafts = session.scalars(
            select(func.count(Draft.id)).where(own).group_by(Draft.document_hash, Draft.concept_key)
        ).all()
        approvals = session.scalars(
            select(func.count(Approval.id))
            .join(Draft, Approval.draft_id == Draft.id)
            .where(own)
            .group_by(Approval.draft_id)
        ).all()
        stored = _extra(drafts) + _extra(approvals)
    else:
        kept = Counter(a["item_id"] for a in memory.approvals) if memory is not None else {}
        stored = _extra(list(kept.values()))
    return {
        "completed": sum(1 for r in rows if ItemState(r.state) in _DRAFTED),
        "model_calls": int(calls),
        "cost_eur": round(float(cost or 0), 6),
        "saves": sum(saves),
        "enqueues": sum(enqueues),
        "repeated_saves": repeated_saves,
        "repeated_enqueues": repeated_enqueues,
        "repeated_side_effects": repeated_saves + repeated_enqueues,
        "repeated_stored": stored,
        "run_state": run.state,
        "stop_reason": run.stop_reason,
    }


def write_e4(report: Mapping[str, Any], out_dir: Path, *, now: datetime) -> tuple[Path, ...]:
    """Write `<stem>-e4.json` and `.md` (as every eval report, `mkc.eval.report`) and the chart
    data `<stem>-e4-chart.csv` (one row per arm and mode, columns `CHART_COLUMNS`). All three
    are created exclusively on one stem; a taken name moves all three to the next (MKC-457)."""
    chart = io.StringIO()
    writer = csv.DictWriter(chart, fieldnames=list(CHART_COLUMNS), lineterminator="\n")
    writer.writeheader()
    writer.writerows(report["chart"])
    files = [*report_files(report, now=now), ("-chart.csv", chart.getvalue(), "")]
    return tuple(write_files(out_dir, report["suite"], files, now=now))
