"""The runs page's API (MKC-40, features 57 and 58): admin only.

- `GET /api/runs`: the runs, newest first (by id), each with its operator (the items'
  `task.operator_id`), mode, state, stop reason, cost and steps, items per state (every
  state, 0 too), its times, trace id and Langfuse link.
  Cost and steps: in full mode the stored turns (`run_usage`, as the run report counts
  them); a baseline run stores no turns, so they come from its `run_log` model rows (as
  `mkc run status` reads them): the sum of their costs and the calls that succeeded.
- `GET /api/runs/limits`: the configured run cost limit (the page's start dialog names it).
- `POST /api/runs` `{operator | items, mode?}`: `mkc run start`'s function (`start_run`);
  the worker runs the run.
- `POST /api/runs/{id}/resume`: `resume_run`; 409 with the reason, 404 for an unknown run.
- `GET /api/runs/{id}/trace`: the run's `run_log` rows in order (one per model call
  attempt, tool call, stop, outage and retrieval), and the Langfuse link. MKC-618: each
  event also carries `cached` and `refused` (its detail), and `items` sums each item of the
  run up: concept key, state, failure reason, model and tool calls, failed calls, cost,
  time taken and its stop.
- `GET /api/runs/{id}/items/{item}/steps` (MKC-618, decision 292): a concept's steps with their
  content, read from its checkpoints: the task message, the prompt version, and per step the
  model's reply, its tool calls with arguments and their results (a large result by ref).
  `.../results/{digest}` and `.../images/{digest}` load a kept result or a rendered image, only
  when one of the item's turns names it. The run log and Langfuse stay content-free (59).
- `GET /api/admin/usage`: database bytes and stored blob bytes; null when unreadable.

The Langfuse link is `<host>/trace/<trace id>` (Langfuse redirects it to the trace in its
project) when both keys are set and the run has a trace id; null otherwise. No route builds a
model client or an executor.
"""

import json
import logging
import re
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Self

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from mkc.api.auth import User, require_admin
from mkc.api.review import Store
from mkc.config import Settings
from mkc.db.models import Blob, Item, Run, RunLog, Turn
from mkc.db.session import get_engine
from mkc.harness.blobs import PREFIX, DbBlobStore
from mkc.harness.limits import run_usage
from mkc.harness.mode import HarnessMode
from mkc.harness.prompts import task_message
from mkc.harness.start import (
    CannotResume,
    ItemSpec,
    NoSuchRun,
    RunOperationError,
    resume_run,
    start_run,
)
from mkc.harness.states import ItemState

log = logging.getLogger("mkc.api")

Admin = Annotated[User, Depends(require_admin)]


class StartBody(BaseModel):
    """Exactly one of `operator` and `items` (the `--items` file's entries)."""

    model_config = ConfigDict(extra="forbid")

    operator: str | None = None
    items: list[ItemSpec] | None = None
    mode: HarnessMode | None = None

    @model_validator(mode="after")
    def _one_source(self) -> Self:
        if (self.operator is None) == (self.items is None):
            raise ValueError("give exactly one of operator and items")
        return self


def langfuse_url(settings: Settings, trace_id: str | None) -> str | None:
    """The run's trace in Langfuse, or None without the keys or a trace id."""
    configured = settings.langfuse_public_key and settings.langfuse_secret_key.get_secret_value()
    if not configured or not trace_id:
        return None
    return f"{settings.langfuse_base_url.rstrip('/')}/trace/{trace_id}"


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _cost(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


def _usage(session: Session, run: Run) -> tuple[Decimal, int]:
    """Cost and steps of `run`, from the source its mode records them in."""
    if run.mode != HarnessMode.BASELINE.value:
        usage = run_usage(session, run.id)
        return usage.cost_eur, usage.steps
    cost, steps = session.execute(
        select(
            func.coalesce(func.sum(RunLog.cost_eur), 0),
            func.count(RunLog.id).filter(RunLog.ok.is_(True)),
        ).where(RunLog.run_id == run.id, RunLog.kind == "model")
    ).one()
    return Decimal(cost or 0), int(steps)


def _flag(row: RunLog, name: str) -> bool:
    """A true/false mark of a run-log row's detail (`cached`, `refused`); false without one."""
    return isinstance(row.detail, dict) and row.detail.get(name) is True


def _item_summary(item: Item, rows: Sequence[RunLog]) -> dict[str, Any]:
    """MKC-618: one item of the trace: its state and failure reason, its calls, failed calls,
    cost and time taken from its run-log rows, and its stop row's name (else null)."""
    own = [r for r in rows if r.item_id == item.id]
    calls = [r for r in own if r.kind in ("model", "tool")]
    costs = [r.cost_eur for r in own if r.cost_eur is not None]
    stop = next((r.name for r in own if r.kind == "stop"), None)
    return {
        "item_id": item.id,
        "concept_key": item.concept_key,
        "state": item.state,
        "failure_reason": item.failure_reason,
        "model_calls": sum(r.kind == "model" for r in own),
        "tool_calls": sum(r.kind == "tool" for r in own),
        "failed_calls": sum(not r.ok for r in calls),
        "cost_eur": _cost(sum(costs, Decimal(0))) if costs else None,
        "latency_ms": sum(r.latency_ms or 0 for r in own),
        "stop": stop,
    }


_DIGEST = re.compile(r"[0-9a-f]{64}")


def _run_item(session: Session, run_id: int, item_id: int) -> Item:
    item = session.get(Item, item_id)
    if item is None or item.run_id != run_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no item {item_id} in run {run_id}")
    return item


def _turns(session: Session, item_id: int) -> Sequence[Turn]:
    return session.scalars(select(Turn).where(Turn.item_id == item_id).order_by(Turn.number)).all()


def _step(turn: Turn) -> dict[str, Any]:
    """One checkpoint as a step: the model's reply, its calls, their results (decision 292)."""
    assistant = turn.assistant or {}
    return {
        "step": turn.number,
        "text": assistant.get("content") or "",
        "calls": [{"id": c.get("id"), "name": c.get("name"), "args": c.get("args")}
                  for c in assistant.get("tool_calls") or []],
        "results": [
            {"tool_call_id": r.get("tool_call_id"), "name": r.get("name"),
             "ok": (r.get("result") or r.get("result_ref") or {}).get("ok"),
             "result": r.get("result"),
             "result_ref": None if "result_ref" not in r else
             {"ref": r["result_ref"]["ref"], "bytes": r["result_ref"].get("bytes")}}
            for r in turn.tool_results or []
        ],
        "cost_eur": _cost(turn.cost_eur),
    }  # fmt: skip


def _named_ref(session: Session, run_id: int, item_id: int, digest: str) -> str:
    """The blob ref of `digest`, when one of the item's turns names it; else 404. A ref the
    item never named is never served (no reads of other items' or runs' blobs)."""
    _run_item(session, run_id, item_id)
    ref = PREFIX + digest
    if _DIGEST.fullmatch(digest) and any(
        ref in json.dumps([t.assistant, t.tool_results]) for t in _turns(session, item_id)
    ):
        return ref
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not part of this item")


def build_router(settings: Settings) -> APIRouter:
    """The routes, bound to the app's settings (the Langfuse keys and the default mode)."""
    router = APIRouter(tags=["runs"])

    @router.get("/api/runs")
    def list_runs(_admin: Admin) -> list[dict[str, Any]]:
        with Session(get_engine()) as session:
            runs = session.scalars(select(Run).order_by(Run.id.desc())).all()
            ids = [r.id for r in runs]
            counts: dict[int, dict[str, int]] = {
                i: dict.fromkeys((s.value for s in ItemState), 0) for i in ids
            }
            for run_id, state, n in session.execute(
                select(Item.run_id, Item.state, func.count(Item.id))
                .where(Item.run_id.in_(ids))
                .group_by(Item.run_id, Item.state)
            ):
                counts[run_id][state] = n
            operators: dict[int, str | None] = dict(
                session.execute(
                    select(Item.run_id, func.min(Item.task["operator_id"].astext))
                    .where(Item.run_id.in_(ids))
                    .group_by(Item.run_id)
                ).all()
            )
            result = []
            for run in runs:
                cost, steps = _usage(session, run)
                result.append(
                    {
                        "id": run.id,
                        "operator": operators.get(run.id),
                        "mode": run.mode,
                        "state": run.state,
                        "stop_reason": run.stop_reason,
                        "cost_eur": str(cost),
                        "steps": steps,
                        "items": counts[run.id],
                        "created_at": _iso(run.created_at),
                        "started_at": _iso(run.started_at),
                        "updated_at": _iso(run.updated_at),
                        "trace_id": run.trace_id,
                        "langfuse_url": langfuse_url(settings, run.trace_id),
                    }
                )
            return result

    @router.get("/api/runs/limits")
    def limits(_admin: Admin) -> dict[str, str]:
        return {"max_cost_eur": str(settings.run_max_cost_eur)}

    @router.post("/api/runs", status_code=status.HTTP_201_CREATED)
    def start(body: StartBody, _admin: Admin) -> dict[str, Any]:
        from mkc import cli  # looked up per request: the CLI's seam, faked in tests

        try:
            started = start_run(
                settings, sessionmaker(get_engine()), mode=body.mode or settings.harness_mode,
                make_documents=cli.make_documents, specs=body.items, operator=body.operator,
            )  # fmt: skip
        except RunOperationError as error:  # the new run rolled back
            code = (
                status.HTTP_422_UNPROCESSABLE_CONTENT
                if error.code == "invalid_args"
                else status.HTTP_502_BAD_GATEWAY
            )
            raise HTTPException(code, detail=str(error)) from None
        return {"id": started.run_id, "state": "running", "mode": started.mode.value,
                "items": started.items}  # fmt: skip

    @router.post("/api/runs/{run_id}/resume")
    def resume(run_id: int, _admin: Admin) -> dict[str, Any]:
        try:
            with sessionmaker(get_engine()).begin() as session:
                before, reason = resume_run(session, run_id)
                state = session.get_one(Run, run_id).state
        except NoSuchRun as error:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from None
        except CannotResume as error:
            raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error)) from None
        return {"id": run_id, "state": state, "was": before, "stop_reason": reason}

    @router.get("/api/runs/{run_id}/trace")
    def trace(run_id: int, _admin: Admin) -> dict[str, Any]:
        with Session(get_engine()) as session:
            run = session.get(Run, run_id)
            if run is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no run {run_id}")
            rows = session.scalars(
                select(RunLog).where(RunLog.run_id == run_id).order_by(RunLog.id)
            ).all()
            events = [
                {"kind": r.kind, "name": r.name, "ok": r.ok, "error": r.error,
                 "item_id": r.item_id, "step": r.step, "cost_eur": _cost(r.cost_eur),
                 "latency_ms": r.latency_ms, "at": _iso(r.created_at),
                 "cached": _flag(r, "cached"), "refused": _flag(r, "refused")}
                for r in rows
            ]  # fmt: skip
            items = session.scalars(
                select(Item).where(Item.run_id == run_id).order_by(Item.id)
            ).all()
            return {
                "run_id": run.id,
                "trace_id": run.trace_id,
                "langfuse_url": langfuse_url(settings, run.trace_id),
                "events": events,
                "items": [_item_summary(item, rows) for item in items],
            }

    @router.get("/api/runs/{run_id}/items/{item_id}/steps")
    def steps(run_id: int, item_id: int, _admin: Admin) -> dict[str, Any]:
        """MKC-618: a concept's steps with their content, from its checkpoints (decision 292)."""
        with Session(get_engine()) as session:
            item = _run_item(session, run_id, item_id)
            version = next(
                (r.detail["prompt_version"] for r in session.scalars(
                    select(RunLog).where(RunLog.item_id == item_id, RunLog.kind == "model")
                    .order_by(RunLog.id))
                 if isinstance(r.detail, dict) and r.detail.get("prompt_version")),
                None,
            )  # fmt: skip
            return {
                "item_id": item.id,
                "concept_key": item.concept_key,
                "task": task_message(item.task),
                "prompt_version": version,
                "prompt_id": None if version is None else version.rsplit(".", 1)[0],
                "steps": [_step(turn) for turn in _turns(session, item_id)],
            }

    @router.get("/api/runs/{run_id}/items/{item_id}/results/{digest}")
    def kept_result(run_id: int, item_id: int, digest: str, _admin: Admin) -> Any:
        """A large tool result kept by ref, when one of the item's turns names it."""
        with Session(get_engine()) as session:
            ref = _named_ref(session, run_id, item_id, digest)
            try:
                return json.loads(DbBlobStore(session).get(ref))
            except KeyError:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail="no such result") from None

    @router.get("/api/runs/{run_id}/items/{item_id}/images/{digest}")
    def image(run_id: int, item_id: int, digest: str, _admin: Admin, store: Store) -> Response:
        """A rendered image, when one of the item's turns names it; PNG only."""
        with Session(get_engine()) as session:
            ref = _named_ref(session, run_id, item_id, digest)
        try:
            data = store.get(ref)
        except KeyError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="no such image") from None
        if not data.startswith(b"\x89PNG"):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not an image")
        headers = {"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"}
        return Response(data, media_type="image/png", headers=headers)

    @router.get("/api/admin/usage")
    def usage(_admin: Admin) -> dict[str, int | None]:
        def read(query: Any) -> int | None:
            try:
                with Session(get_engine()) as session:
                    value = session.scalar(query)
                    return None if value is None else int(value)
            except SQLAlchemyError as error:  # details stay in the server log
                log.error("usage unavailable: %s", type(error).__name__)
                return None

        return {
            "database_bytes": read(text("select pg_database_size(current_database())")),
            "storage_bytes": read(select(func.coalesce(func.sum(Blob.size), 0))),
        }

    return router
