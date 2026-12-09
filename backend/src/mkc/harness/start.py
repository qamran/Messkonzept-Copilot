"""Starting and resuming a run: the one code path of `mkc run start` and `POST /api/runs`
(MKC-40, coordinator ruling 1), and of `POST /api/runs/{id}/resume`.

- `start_run` creates the run (`running`, in its mode) and its `queued` items in one
  transaction; nothing is visible to a worker before the commit. With an operator, the
  run-level operations fetch and segment its catalogue (one item per concept region,
  MKC-21); a failed operation raises `RunOperationError` and the new run rolls back. With
  `lease_owner` the run is created leased to that owner, so no worker can take it before
  `mkc run start --inline` claims it (PR #167 finding 5, MKC-436, decision 172).
- With `lease_owner`, both need `lease_seconds` > 0: an owner alone is refused with
  `ValueError` before anything changes, so no lease is born expired (MKC-487, decision 204).
- `resume_run` brings a `stopped` run back to `running` (stop reason and `started_at`
  cleared); a `running` or `waiting_for_database` run stays as it is. With `lease_owner`
  (`mkc run resume --inline`) the run is leased to that owner in the same transaction, so no
  worker can take it before the CLI runs it; a lease another owner holds and has not expired
  is refused with `LeasedElsewhere` and nothing changes (PR #456 review note 1, MKC-457,
  decision 174). The state change is flushed before the claim's SELECT, so the lease never
  depends on the session's autoflush (MKC-487, decision 204).

Neither builds a model client or runs the run: the worker does (or `mkc run start --inline`).
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.config import Settings
from mkc.db.models import Item, Run
from mkc.extraction.operations import DocumentOps
from mkc.harness.mode import HarnessMode
from mkc.harness.registry import default_registry
from mkc.harness.states import ItemState, RunState, transition
from mkc.harness.tools import ToolEnv
from mkc.models.types import ToolCall
from mkc.worker.lease import claim_run

MakeDocuments = Callable[[Settings, sessionmaker[Session]], DocumentOps]


class ItemSpec(BaseModel):
    """One line of the items file: what an item is told and keyed by."""

    model_config = ConfigDict(extra="forbid")

    concept_key: str = Field(min_length=1)
    document_hash: str = Field(min_length=1)
    task: dict[str, Any]


class RunOperationError(Exception):
    """A run-level operation (`fetch_document`, `segment_document`) failed."""

    def __init__(self, name: str, code: str, message: str) -> None:
        super().__init__(f"{name}: {code}: {message}")
        self.name, self.code, self.message = name, code, message


class NoSuchRun(LookupError):
    def __init__(self, run_id: int) -> None:
        super().__init__(f"no run {run_id}")


class CannotResume(ValueError):
    def __init__(self, run_id: int, state: str) -> None:
        super().__init__(f"run {run_id} is {state}; nothing to resume")
        self.run_state = state


def _lease_length(lease_owner: str | None, lease_seconds: float | None) -> float:
    """The lease length to use; an owner without `lease_seconds` > 0 is refused."""
    if lease_owner is None:
        return 0.0
    if lease_seconds is None or not lease_seconds > 0:
        raise ValueError(f"lease owner {lease_owner} needs lease_seconds > 0, not {lease_seconds}")
    return lease_seconds


class LeasedElsewhere(RuntimeError):
    def __init__(self, run_id: int, holder: str | None) -> None:
        super().__init__(f"run {run_id} is leased by {holder}; not resumed here")
        self.holder = holder


@dataclass(frozen=True)
class FetchedDocument:
    """What the operator's fetch and segment found (the CLI prints it)."""

    operator: str
    edition: str
    new_edition: bool
    sha256: str
    page_count: int
    concepts: int


@dataclass(frozen=True)
class StartedRun:
    run_id: int
    mode: HarnessMode
    items: int
    document: FetchedDocument | None = field(default=None)


def start_run(
    settings: Settings,
    sessions: sessionmaker[Session],
    *,
    mode: HarnessMode,
    make_documents: MakeDocuments,
    specs: list[ItemSpec] | None = None,
    operator: str | None = None,
    lease_owner: str | None = None,
    lease_seconds: float | None = None,
) -> StartedRun:
    """Create a run with one queued item per spec, or per concept of `operator`; with
    `lease_owner`, leased to it for `lease_seconds` (needed, > 0)."""
    if (specs is None) == (operator is None):
        raise ValueError("give exactly one of specs and operator")
    lease_seconds = _lease_length(lease_owner, lease_seconds)
    document = None
    with sessions.begin() as session:
        run = Run(state=RunState.RUNNING.value, mode=mode.value)
        session.add(run)
        session.flush()
        if operator is not None:
            document, specs = _operator_items(settings, sessions, make_documents, operator, run.id)
        assert specs is not None
        session.add_all(
            Item(run_id=run.id, concept_key=s.concept_key, document_hash=s.document_hash,
                 task=s.task, state=ItemState.QUEUED.value)
            for s in specs
        )  # fmt: skip
        if lease_owner is not None:  # from the clock, not the transaction's start: after a fetch
            run.lease_owner = lease_owner
            run.lease_expires_at = func.clock_timestamp() + func.make_interval(
                0, 0, 0, 0, 0, 0, lease_seconds
            )
        run_id = run.id
    return StartedRun(run_id=run_id, mode=mode, items=len(specs), document=document)


def _operator_items(
    settings: Settings,
    sessions: sessionmaker[Session],
    make_documents: MakeDocuments,
    operator: str,
    run_id: int,
) -> tuple[FetchedDocument, list[ItemSpec]]:
    """Fetch and segment through the run-level operations; one item per concept region."""
    registry = default_registry(documents=make_documents(settings, sessions))
    env = ToolEnv(run_id=run_id)

    def run_operation(name: str, **args: Any) -> Any:
        result = registry.execute(ToolCall(id=name, name=name, args=args), "run", env)
        if result.error is not None:
            raise RunOperationError(name, result.error.code, result.error.message)
        return result.data

    doc = run_operation("fetch_document", operator_id=operator)
    found = run_operation("segment_document", document_hash=doc["sha256"])
    fetched = FetchedDocument(
        operator=operator, edition=doc["edition"], new_edition=bool(doc["new_edition"]),
        sha256=doc["sha256"], page_count=doc["page_count"], concepts=len(found["regions"]),
    )  # fmt: skip
    specs = [
        ItemSpec(
            concept_key=region["number_hint"] or f"page-{region['page']}",
            document_hash=doc["sha256"],
            task={"operator_id": operator, "edition": doc["edition"], **region},
        )
        for region in found["regions"]
    ]
    return fetched, specs


def operator_specs(
    settings: Settings,
    sessions: sessionmaker[Session],
    make_documents: MakeDocuments,
    operator: str,
) -> list[ItemSpec]:
    """The items `start_run(operator=...)` would queue, without a run (MKC-626.1: E6 on an
    eval database that holds no items). The run-level operations fetch and segment; no model
    call. Raises `RunOperationError` when one fails."""
    return _operator_items(settings, sessions, make_documents, operator, 0)[1]


def resume_run(
    session: Session,
    run_id: int,
    *,
    lease_owner: str | None = None,
    lease_seconds: float | None = None,
) -> tuple[str, str | None]:
    """Resume run `run_id` in the caller's transaction; with `lease_owner`, lease it to that
    owner for `lease_seconds` (needed, > 0) in the same transaction. Returns its state before
    and its stop reason. Raises `ValueError` (an owner without `lease_seconds`, before any
    read), `NoSuchRun`, `CannotResume` or `LeasedElsewhere` (the caller rolls back)."""
    lease_seconds = _lease_length(lease_owner, lease_seconds)
    run = session.scalars(select(Run).where(Run.id == run_id).with_for_update()).first()
    if run is None:
        raise NoSuchRun(run_id)
    state, reason = RunState(run.state), run.stop_reason
    if state is RunState.STOPPED:
        run.state = transition(state, RunState.RUNNING).value
        run.stop_reason = None
        run.started_at = None  # the wall-time limit counts from this resume
    elif state not in (RunState.RUNNING, RunState.WAITING_FOR_DATABASE):
        raise CannotResume(run_id, state.value)
    if lease_owner is not None:  # the row is locked: claim_run's lease rule, in this transaction
        holder = run.lease_owner
        session.flush()  # the claim's SELECT filters on the new state: never rely on autoflush
        claimed = claim_run(session, owner=lease_owner, lease_seconds=lease_seconds, run_id=run_id)
        if claimed is None:
            raise LeasedElsewhere(run_id, holder)
    return state.value, reason
