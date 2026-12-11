"""What the baseline ("simple loop") keeps in memory instead of the database (MKC-20.2).

With `durable_queue` off, `process_run` serves the items in `RunMemory.todo`, keeps turns
and end states here, and writes the end states once, when the run ends (`write_report`). A
crash or SIGTERM before that writes nothing, so the next attempt restarts from zero. With
`durable_approvals` off, `save_draft` appends to `approvals` with no key: a second save adds
a second entry, and every entry dies with the process (decision 60). The harness's
`enqueue_approval` then marks the item's last entry queued and its end `pending_approval`, so
the report walks `running -> draft_saved -> pending_approval` (MKC-23, decision 83); no
`draft` or `approval` row is written.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.db.models import Item
from mkc.harness.checkpoint import TurnRecord
from mkc.harness.drafts import draft_body, item_operator, stamp_source
from mkc.harness.limits import RunUsage
from mkc.harness.states import ItemState, transition
from mkc.harness.tools import ToolEnv, ToolRefused

_OPEN = (ItemState.QUEUED.value, ItemState.RUNNING.value)


@dataclass
class RunMemory:
    """One baseline attempt at a run: its queue, turns, end states and pending approvals."""

    run_id: int
    todo: list[int] = field(default_factory=list)
    turns: dict[int, list[TurnRecord]] = field(default_factory=dict)
    ends: dict[int, tuple[ItemState, str | None]] = field(default_factory=dict)
    approvals: list[dict[str, Any]] = field(default_factory=list)
    started: float = field(default_factory=time.monotonic)
    operators: dict[int, str] = field(default_factory=dict)
    """Each open item's operator (`item_operator`, decision 327), read once by `load`."""

    @classmethod
    def load(cls, session: Session, run_id: int) -> "RunMemory":
        """The run's open items (`queued` or `running`, in id order) and their operators,
        read once."""
        rows = session.execute(
            select(Item.id, Item.document_hash, Item.task)
            .where(Item.run_id == run_id, Item.state.in_(_OPEN))
            .order_by(Item.id)
        ).all()
        operators = {
            row.id: operator
            for row in rows
            if (operator := item_operator(session, row.document_hash, row.task)) is not None
        }
        return cls(run_id, todo=[row.id for row in rows], operators=operators)

    def next(self) -> int | None:
        """Claim the next item in memory."""
        return self.todo.pop(0) if self.todo else None

    def add_turn(self, turn: TurnRecord) -> None:
        self.turns.setdefault(turn.item_id, []).append(turn)

    def item_usage(self, item_id: int) -> tuple[int, Decimal]:
        turns = self.turns.get(item_id, [])
        return len(turns), sum((t.cost_eur for t in turns), Decimal(0))

    def end(self, item_id: int, state: ItemState, reason: str | None) -> None:
        self.ends[item_id] = (state, reason)

    def usage(self) -> RunUsage:
        """Turns and cost in memory, wall time since this attempt began."""
        turns = [t for item in self.turns.values() for t in item]
        cost = sum((t.cost_eur for t in turns), Decimal(0))
        return RunUsage(len(turns), cost, time.monotonic() - self.started)

    def write_report(self, session: Session) -> None:
        """Write the items that ended: `queued -> running -> end`, with their reasons. Items
        not ended stay as they are. The caller fences and commits."""
        for item_id, (state, reason) in self.ends.items():
            item = session.get_one(Item, item_id)
            current = ItemState(item.state)
            if current is ItemState.QUEUED:
                current = transition(current, ItemState.RUNNING)
            if current is ItemState.RUNNING and state is ItemState.PENDING_APPROVAL:
                current = transition(current, ItemState.DRAFT_SAVED)  # saved, then queued
            item.state = transition(current, state).value
            item.failure_reason = reason
        self.ends.clear()
        session.flush()


def make_memory_save_draft(memory: RunMemory) -> Callable[[BaseModel, ToolEnv], Any]:
    """`save_draft` without a key or a row: every call appends one pending approval."""

    def save_draft(args: BaseModel, env: ToolEnv) -> Any:
        operator = memory.operators.get(env.item_id) if env.item_id is not None else None
        body = stamp_source(draft_body(args), env.document_hash, operator)  # decisions 319, 327
        memory.approvals.append(
            {
                "document_hash": env.document_hash,
                "concept_key": env.concept_key,
                "item_id": env.item_id,
                "body": body,
            }
        )
        return {"draft_id": f"{MEMORY_PREFIX}{len(memory.approvals)}"}

    return save_draft


MEMORY_PREFIX = "memory-"
"""In-memory draft ids are `memory-<n>`, `n` the 1-based place in `RunMemory.approvals`."""


def memory_draft_id(memory: RunMemory, item_id: int) -> str | None:
    """The id of the item's last in-memory save, or None if it saved nothing here."""
    places = [n for n, a in enumerate(memory.approvals, start=1) if a["item_id"] == item_id]
    return f"{MEMORY_PREFIX}{places[-1]}" if places else None


def make_memory_enqueue(memory: RunMemory) -> Callable[[BaseModel, ToolEnv], Any]:
    """`enqueue_approval` with durable approvals off: mark the entry queued, in memory only."""

    def enqueue_approval(args: BaseModel, env: ToolEnv) -> Any:
        draft_id = str(args.model_dump()["draft_id"])
        place = draft_id.removeprefix(MEMORY_PREFIX)
        if not (place.isascii() and place.isdigit()) or not 1 <= int(place) <= len(
            memory.approvals
        ):
            raise ToolRefused("invalid_args", f"no in-memory draft {draft_id!r}")
        entry = memory.approvals[int(place) - 1]
        if entry["item_id"] != env.item_id:
            raise ToolRefused("invalid_args", f"{draft_id} is not item {env.item_id}'s draft")
        entry["queued"] = True
        return {"approval_id": draft_id}

    return enqueue_approval
