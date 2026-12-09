"""E4's third arm: the extraction item loop as a LangGraph graph (MKC-55, feature 77, ADR 001).

An evaluation arm only: the harness loop (`mkc.harness.loop`) stays the product path, and
only E4 (`run_e4(..., langgraph=True)`, `mkc eval e4 --langgraph`) imports this module.
LangGraph comes from the optional extra `langgraph-arm`; importing this module never imports
it, and `require_langgraph()` names the install command when it is missing (ruling A-55-2).

The port keeps what the comparison holds fixed: the system prompt, the task message, the
item tools (`registry.for_context("item")`, none with a side effect), the tool-result
wrapping, the re-prompt, the retry (`call_model`), the limits and the fault hooks. Every model
call goes through `ModelClient.chat_with_tools`; no LangChain chat model is bound here. A
saved draft is queued by harness code (`enqueue_approval`), never by the model.

What the graph does differently is where an item's progress lives:

- Two nodes, `model` and `tools`. `model` checks the limits and makes one model call (one
  step); `tools` runs the reply's calls. Conditional edges: `model` goes to `tools` when the
  reply has calls, back to `model` after a re-prompt, and to the end when the item ended;
  `tools` goes back to `model` or to the end.
- LangGraph's checkpointer holds the item's state (its messages, steps, cost, re-prompts and
  tool failures as plain JSON) after every node, on one thread per run and item. A resume
  continues from the thread's last checkpoint; with an empty saver the item starts from its
  task. No `turn` row is written: the checkpointer is this arm's checkpoint.
- The run limits count the steps and cost in the run's item threads (the harness counts its
  `turn` rows); the wall time comes from the run's `started_at`, as in the harness.
- A stop that leaves the item `running` (a run limit, `model_unavailable`, `setup_error`)
  leaves the graph by an exception, so the thread's next run repeats the `model` node.

The queue around the graph is the harness's full-mode queue in plain Python: `running`
items before `queued`, saved drafts queued for approval, an empty queue settles the run.
"""

import importlib
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from functools import partial
from typing import Any, NoReturn, TypedDict

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item
from mkc.harness.faults import FaultInjector
from mkc.harness.limits import (
    Limits,
    RunUsage,
    StopReason,
    run_limit_hit,
    run_usage,
    start_clock,
    stop_run,
)
from mkc.harness.loop import (
    _TOOL_SPEND,
    DRAFT_LOCKED,
    ROLE,
    SAVE_TOOL,
    SETUP_ERRORS,
    ItemOutcome,
    _code,
    _enqueue_saved,
    _run_calls,
    _ToolErrorEscaped,
    _unfenced,
    _with_ids,
    reply_call_cap,
)
from mkc.harness.prompts import PROMPT_ID, REPROMPT, task_message
from mkc.harness.queue import has_work, next_item, resumable_item, settle_run
from mkc.harness.registry import default_registry
from mkc.harness.retry import RetriesExhausted, call_model
from mkc.harness.states import ItemState, transition
from mkc.harness.tools import ToolEnv, ToolRegistry, ToolTracer
from mkc.models.client import ModelClient, TraceScope
from mkc.models.types import Message, ModelAuthError, ModelReply

EXTRA = "langgraph-arm"
"""The optional extra that installs LangGraph (`pyproject.toml`); never in the image or CI's
sync."""

INSTALL_HINT = (
    f"the LangGraph arm needs the optional extra `{EXTRA}`: run `uv sync --extra {EXTRA}` in "
    "backend/ (the image and CI's sync do not install it)"
)

THREAD = "run-{run_id}-item-{item_id}"
"""The checkpointer thread of one item of one run."""


class LangGraphMissing(Exception):
    """LangGraph is not installed (the optional extra `langgraph-arm`)."""


@dataclass(frozen=True)
class LangGraph:
    """The two LangGraph modules the arm uses, imported only on demand."""

    graph: Any
    """`langgraph.graph` (`StateGraph`, `START`, `END`)."""
    memory: Any
    """`langgraph.checkpoint.memory` (`InMemorySaver`)."""


def require_langgraph() -> LangGraph:
    """LangGraph's modules, or `LangGraphMissing` with the install command. Imports on every
    call, so a missing package is found whenever it is asked for."""
    try:
        graph = importlib.import_module("langgraph.graph")
        memory = importlib.import_module("langgraph.checkpoint.memory")
    except ImportError as error:
        raise LangGraphMissing(INSTALL_HINT) from error
    return LangGraph(graph, memory)


class _State(TypedDict):
    """One item's state in the graph; plain JSON, so any LangGraph saver can keep it."""

    item_id: int
    document_hash: str
    concept_key: str
    messages: list[dict[str, Any]]
    pending: dict[str, Any] | None
    """The assistant message whose tool calls `tools` runs next."""
    steps: int
    cost: str
    reprompts: int
    failures: dict[str, int]
    outcome: dict[str, Any] | None
    """How the item ended (`state`, `reason`); None while it runs."""


class _Halt(Exception):
    """The item stays `running` (the run stopped): leave the graph without a checkpoint of
    this node, so the thread's next run repeats it."""

    def __init__(self, outcome: ItemOutcome) -> None:
        super().__init__(outcome.reason)
        self.outcome = outcome


def _sleep(seconds: float) -> bool:
    time.sleep(seconds)
    return False


def _never() -> bool:
    return False


@dataclass
class _Arm:
    """What the nodes close over: one run, one process."""

    run_id: int
    session: Session
    client: ModelClient
    registry: ToolRegistry
    limits: Limits
    faults: FaultInjector | None
    graph: Any = None
    prompt_version: str | None = None
    """The system prompt's version (MKC-595.14): resolved when an item starts."""

    # --- the graph ------------------------------------------------------------------------

    def build(self, lg: LangGraph, checkpointer: Any) -> None:
        g = lg.graph.StateGraph(_State)
        g.add_node("model", self.model)
        g.add_node("tools", self.tools)
        g.add_edge(lg.graph.START, "model")
        g.add_conditional_edges("model", _after_model, ["tools", "model", lg.graph.END])
        g.add_conditional_edges("tools", _after_tools, ["model", lg.graph.END])
        self.graph = g.compile(checkpointer=checkpointer)

    def config(self, item_id: int) -> dict[str, Any]:
        thread = THREAD.format(run_id=self.run_id, item_id=item_id)
        # two nodes per step, one more for the step-limit check: LangGraph's own recursion
        # limit never ends an item before `max_steps_item` does
        limit = 2 * self.limits.max_steps_item + 5
        return {"configurable": {"thread_id": thread}, "recursion_limit": limit}

    def run_item(self, item_id: int) -> ItemOutcome:
        """Run one claimed item through the graph: from its thread's last checkpoint when
        there is one to continue from, else from its task."""
        config = self.config(item_id)
        start: _State | None = None
        prompt = self.client.prompt(PROMPT_ID)
        self.prompt_version = prompt.version
        if not self.graph.get_state(config).next:
            item = self.session.get_one(Item, item_id)
            task = [Message(role="system", content=prompt.text),
                    Message(role="user", content=task_message(item.task))]  # fmt: skip
            start = _State(item_id=item.id, document_hash=item.document_hash,
                           concept_key=item.concept_key,
                           messages=[m.model_dump(mode="json") for m in task], pending=None,
                           steps=0, cost="0", reprompts=0, failures={}, outcome=None)  # fmt: skip
            self.session.commit()
        try:
            final = self.graph.invoke(start, config, durability="sync")
        except _Halt as halt:
            return halt.outcome
        outcome = final["outcome"]
        return ItemOutcome(item_id, ItemState(outcome["state"]), outcome["reason"],
                           final["steps"], Decimal(final["cost"]))  # fmt: skip

    # --- the nodes ------------------------------------------------------------------------

    def model(self, state: _State) -> dict[str, Any]:
        """One step: the limits, then one model call through `ModelClient`."""
        item_id, step, cost = state["item_id"], state["steps"] + 1, Decimal(state["cost"])
        if step > self.limits.max_steps_item:
            return self._end(item_id, self.limits.max_steps_item, cost, ItemState.FAILED,
                             StopReason.STEP_LIMIT)  # fmt: skip
        hit = run_limit_hit(self.usage(), self.limits)
        if hit is not None:
            self._stop(item_id, hit, None, step - 1, cost)
        self.session.commit()  # no transaction stays open across the model call
        messages = tuple(Message.model_validate(m) for m in state["messages"])
        specs = [tool.to_spec() for tool in self.registry.for_context("item")]
        scope = TraceScope(self.run_id, item_id, step)
        model_call: Callable[[], ModelReply] = partial(
            self.client.chat_with_tools, ROLE, messages, specs, scope=scope,
            prompt_version=self.prompt_version,
        )  # fmt: skip
        if self.faults is not None:
            model_call = self.faults.model(model_call)
        try:
            reply = call_model(model_call, limits=self.limits, sleep=_sleep,
                               should_stop=_never)  # fmt: skip
        except RetriesExhausted as exhausted:
            cause = exhausted.__cause__
            self._stop(item_id, StopReason.MODEL_UNAVAILABLE,
                       f"{type(cause).__name__}: {cause}"[:300], step - 1, cost)  # fmt: skip
        except SETUP_ERRORS as error:
            self._stop(item_id, StopReason.SETUP_ERROR, type(error).__name__, step - 1, cost)
        except Exception as error:
            return self._end(item_id, step, cost, ItemState.FAILED, StopReason.MODEL_ERROR,
                             type(error).__name__)  # fmt: skip
        cost += Decimal(str(reply.usage.cost_eur))
        calls = _with_ids(reply.tool_calls, step)
        assistant = Message(role="assistant", content=reply.text, tool_calls=calls)
        update: dict[str, Any] = {"steps": step, "cost": str(cost)}
        self._progress(item_id)
        if calls:
            return {**update, "pending": assistant.model_dump(mode="json")}
        if state["reprompts"] >= self.limits.max_reprompts:
            return self._end(item_id, step, cost, ItemState.FAILED, StopReason.MALFORMED_OUTPUT)
        reprompt = Message(role="user", content=REPROMPT)
        added = [m.model_dump(mode="json") for m in (assistant, reprompt)]
        return {**update, "reprompts": state["reprompts"] + 1,
                "messages": [*state["messages"], *added]}  # fmt: skip

    def tools(self, state: _State) -> dict[str, Any]:
        """Run the pending reply's tool calls in the item context, as the harness does."""
        assert state["pending"] is not None
        assistant = Message.model_validate(state["pending"])
        item_id, calls, step = state["item_id"], assistant.tool_calls, state["steps"]
        env = ToolEnv(self.run_id, item_id, state["document_hash"],
                      state["concept_key"], step=step)  # fmt: skip
        self.session.commit()  # no transaction stays open while the tools run
        spend: list[Decimal] = []  # the tools' own model calls (`mkc.harness.loop.charge`)
        token = _TOOL_SPEND.set(spend)
        try:
            results, saved = _run_calls(self.registry, calls, env, None, self.faults,
                                        reply_call_cap(self.limits))  # fmt: skip
        except _ToolErrorEscaped as escaped:
            cost = Decimal(state["cost"]) + sum(spend, Decimal(0))
            name = type(escaped.error).__name__
            if isinstance(escaped.error, ModelAuthError):  # a tool's own call (decision 95)
                self._stop(item_id, StopReason.SETUP_ERROR, name, step - 1, cost)
            return self._end(item_id, step, cost, ItemState.FAILED, StopReason.TOOL_ERROR, name)
        finally:
            _TOOL_SPEND.reset(token)
        cost = Decimal(state["cost"]) + sum(spend, Decimal(0))
        if saved:
            return self._end(item_id, step, cost, ItemState.DRAFT_SAVED, None)
        if any(_code(r) == DRAFT_LOCKED for r in results if r["name"] == SAVE_TOOL):
            return self._end(item_id, step, cost, ItemState.FAILED, StopReason.TOOL_ERROR,
                             DRAFT_LOCKED)  # fmt: skip
        failures = Counter(state["failures"])
        failures.update(r["name"] for r in results if not r["result"]["ok"])
        over = [name for name, n in failures.items() if n > self.limits.max_retries_tool]
        if over:
            return self._end(item_id, step, cost, ItemState.FAILED, StopReason.TOOL_RETRIES,
                             over[0])  # fmt: skip
        tool_messages = [
            Message(role="tool", content=r["content"], tool_call_id=r["tool_call_id"])
            for r in results
        ]
        added = [m.model_dump(mode="json") for m in (assistant, *tool_messages)]
        return {"cost": str(cost), "pending": None, "failures": dict(failures),
                "messages": [*state["messages"], *added]}  # fmt: skip

    # --- what the nodes write -------------------------------------------------------------

    def usage(self) -> RunUsage:
        """The run's steps and cost from its item threads' checkpoints, and its wall time
        from `started_at` (`run_usage`; this arm writes no `turn` row)."""
        ids = self.session.scalars(select(Item.id).where(Item.run_id == self.run_id)).all()
        steps, cost = 0, Decimal(0)
        for item_id in ids:
            values = self.graph.get_state(self.config(item_id)).values
            steps += values.get("steps", 0)
            cost += Decimal(values.get("cost", "0"))
        return RunUsage(steps, cost, run_usage(self.session, self.run_id).wall_s)

    def _progress(self, item_id: int) -> None:
        """A step was made: the item's resume count starts again (as a stored turn does)."""
        self.session.execute(
            update(Item).where(Item.id == item_id).values(attempts_without_progress=0)
        )
        self.session.commit()

    def _stop(
        self, item_id: int, reason: StopReason, detail: str | None, steps: int, cost: Decimal
    ) -> NoReturn:
        """Stop the run; the item keeps its place and its thread (decision 58)."""
        stop_run(self.session, self.run_id, reason, usage=self.usage(), fence=_unfenced,
                 item_id=item_id, detail=detail)  # fmt: skip
        raise _Halt(ItemOutcome(item_id, ItemState.RUNNING, reason.value, steps, cost))

    def _end(
        self,
        item_id: int,
        steps: int,
        cost: Decimal,
        end: ItemState,
        reason: StopReason | None,
        detail: str | None = None,
    ) -> dict[str, Any]:
        """Write the item's end state (and its failure reason) and end the graph."""
        stored = None
        if reason is not None:
            stored = f"{reason.value}: {detail}" if detail else reason.value
        item = self.session.get_one(Item, item_id)
        item.state = transition(ItemState(item.state), end).value
        item.failure_reason = stored
        self.session.commit()
        return {"steps": steps, "cost": str(cost), "pending": None,
                "outcome": {"state": end.value, "reason": stored}}  # fmt: skip


def _after_model(state: _State) -> str:
    if state["outcome"] is not None:
        return "__end__"
    return "tools" if state["pending"] is not None else "model"


def _after_tools(state: _State) -> str:
    return "__end__" if state["outcome"] is not None else "model"


def execute_run_graph(
    run_id: int,
    *,
    session: Session,
    sessions: sessionmaker[Session],
    client: ModelClient,
    limits: Limits,
    checkpointer: Any = None,
    registry: ToolRegistry | None = None,
    tool_tracers: tuple[ToolTracer, ...] = (),
    faults: FaultInjector | None = None,
) -> list[ItemOutcome]:
    """Process the run's items through the graph until the queue is empty, then settle the
    run (`awaiting_approval` while its drafts wait). `checkpointer` is a LangGraph saver
    (None: a new in-memory saver); `registry` defaults to the full-mode registry. A run limit
    stops the run as the harness does; an `InjectedKill` leaves this function."""
    lg = require_langgraph()
    if checkpointer is None:
        checkpointer = lg.memory.InMemorySaver()
    if registry is None:
        registry = default_registry(tool_tracers, sessions=sessions)
    arm = _Arm(run_id, session, client, registry, limits, faults)
    arm.build(lg, checkpointer)
    outcomes: list[ItemOutcome] = []
    start_clock(session, run_id)
    session.commit()
    _enqueue_saved(session, registry, run_id, _unfenced)  # drafts a kill left unqueued
    while has_work(session, run_id):
        hit = run_limit_hit(arm.usage(), limits)
        if hit is not None:
            stop_run(session, run_id, hit, usage=arm.usage(), fence=_unfenced)
            return outcomes
        item = resumable_item(session, run_id)
        resumed = item is not None
        if item is None:
            item = next_item(session, run_id)
        else:
            item.attempts_without_progress += 1
        item_id = None if item is None else item.id
        attempts = 0 if item is None else item.attempts_without_progress
        session.commit()  # the claim is durable before the first model call
        if item_id is None:
            break
        if resumed and attempts > limits.max_resumes_item:
            outcomes.append(_resume_limit(session, item_id))
            continue
        outcomes.append(arm.run_item(item_id))
        if faults is not None:
            faults.item_ended(outcomes[-1])  # `kill_during_approval`: before the enqueue
        if outcomes[-1].state is ItemState.DRAFT_SAVED:
            _enqueue_saved(session, registry, run_id, _unfenced)
        if outcomes[-1].state is ItemState.RUNNING:
            return outcomes
    settle_run(session, run_id)
    session.commit()
    return outcomes


def _resume_limit(session: Session, item_id: int) -> ItemOutcome:
    """An item resumed more often than `max_resumes_item` without progress fails."""
    item = session.get_one(Item, item_id)
    item.state = transition(ItemState(item.state), ItemState.FAILED).value
    item.failure_reason = StopReason.RESUME_LIMIT.value
    session.commit()
    return ItemOutcome(item_id, ItemState.FAILED, StopReason.RESUME_LIMIT.value, 0, Decimal(0))
