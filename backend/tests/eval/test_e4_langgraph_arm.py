"""MKC-55 (criterion 1; rulings A-55-3 and A-55-4): the extraction item loop ported to a
LangGraph graph with LangGraph's checkpointer. Tier B: needs `langgraph` (see
`tests.eval.langgraph_arm`: skipped without it, failed with `MKC_TEST_LANGGRAPH=1`).

No live call: `ScriptedAgent` (MKC-32) answers behind a real `ModelClient`, deciding from the
conversation (no tool result yet: `extract_text`; else `save_draft`). Each item takes two
model calls. Where a test is parametrized over `harness` and `langgraph`, the `harness` case
runs today's `execute_run` in full mode and is a guard (green): it shows the fixture, and
that the graph must behave as the harness loop does.
"""

from collections.abc import Callable, Sequence
from typing import Any

import pytest

from tests.eval.langgraph_arm import new_run, require_package, specs

require_package()  # before anything imports the arm

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402
from sqlalchemy import Engine, func, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from mkc.db.models import Approval, Draft, Item, Run  # noqa: E402
from mkc.harness.faults import FaultInjector, FaultPlan, InjectedKill  # noqa: E402
from mkc.harness.limits import Limits  # noqa: E402
from mkc.harness.registry import default_registry  # noqa: E402
from mkc.harness.runner import execute_run  # noqa: E402
from mkc.harness.tools import ToolTrace  # noqa: E402
from mkc.models.client import CallTrace, ModelClient  # noqa: E402
from tests.eval.test_e4_runner import LIMITS, ScriptedAgent  # noqa: E402
from tests.extraction.drafts import valid_draft  # noqa: E402
from tests.harness.test_loop import config  # noqa: E402
from tests.models.fakes import FakeChatModel, ai  # noqa: E402

LOOP_KINDS = ("harness", "langgraph")
RUN_OPERATIONS = {"fetch_document", "segment_document", "enqueue_approval", "commit_record"}


def client_for(agent: FakeChatModel, tracers: Sequence[Any] = ()) -> ModelClient:
    return ModelClient(config(), lambda provider, name, timeout: agent, mode="live",
                       tracers=list(tracers))  # fmt: skip


def drive(
    kind: str,
    sessions: sessionmaker[Session],
    run_id: int,
    agent: FakeChatModel,
    *,
    limits: Limits = LIMITS,
    checkpointer: Any = None,
    faults: FaultInjector | None = None,
    model_tracers: Sequence[Any] = (),
    tool_tracers: tuple[Callable[[ToolTrace], None], ...] = (),
) -> Any:
    """One process of the run in the harness loop (full mode) or the LangGraph arm."""
    client = client_for(agent, model_tracers)
    with sessions() as session:
        if kind == "harness":
            return execute_run(run_id, session=session, sessions=sessions, client=client,
                               limits=limits, tool_tracers=tool_tracers,
                               faults=faults).outcomes  # fmt: skip
        from mkc.eval.e4_langgraph import execute_run_graph

        return execute_run_graph(run_id, session=session, sessions=sessions, client=client,
                                 limits=limits, checkpointer=checkpointer,
                                 tool_tracers=tool_tracers, faults=faults)  # fmt: skip


def saver() -> Any:
    from langgraph.checkpoint.memory import InMemorySaver

    return InMemorySaver()


def states(engine: Engine, run_id: int) -> list[str]:
    with Session(engine) as session:
        return list(
            session.scalars(select(Item.state).where(Item.run_id == run_id).order_by(Item.id))
        )


def run_row(engine: Engine, run_id: int) -> tuple[str, str | None]:
    with Session(engine) as session:
        run = session.get_one(Run, run_id)
        return run.state, run.stop_reason


def rows(engine: Engine, model: Any, document_hash: str) -> int:
    with Session(engine) as session:
        if model is Approval:
            query = select(func.count(Approval.id)).join(Draft, Approval.draft_id == Draft.id)
            return session.scalar(query.where(Draft.document_hash == document_hash)) or 0
        return session.scalar(
            select(func.count(Draft.id)).where(Draft.document_hash == document_hash)
        ) or 0  # fmt: skip


def conversation(messages: list[BaseMessage]) -> list[tuple[Any, ...]]:
    """What the model was sent, without the ids a run gives (types, text, tool calls)."""
    out: list[tuple[Any, ...]] = []
    for m in messages:
        calls = [(c["name"], c["args"]) for c in getattr(m, "tool_calls", None) or []]
        out.append((type(m).__name__, m.content, calls))
    return out


def bound_names(agent: FakeChatModel) -> set[str]:
    return {t["function"]["name"] for t in agent.bound_tools}


def item_tool_names() -> set[str]:
    return {t.name for t in default_registry().for_context("item")}


# --- the same item, drafted the same way ---------------------------------------------------


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_the_item_is_drafted_and_queued_for_approval(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    doc = f"sha256:{kind}-draft"
    run_id = new_run(sessions, specs(1, document_hash=doc))
    agent = ScriptedAgent(responses=[ai("unused")])
    outcomes = drive(kind, sessions, run_id, agent)
    assert [o.state.value for o in outcomes] == ["draft_saved"]
    assert len(agent.seen) == 2
    assert states(engine, run_id) == ["pending_approval"]
    assert rows(engine, Draft, doc) == 1  # one draft by key (document hash, concept key)
    assert rows(engine, Approval, doc) == 1  # queued by harness code, never by the model
    assert run_row(engine, run_id) == ("awaiting_approval", None)  # settled as the harness does


def test_the_graph_sends_the_harness_loops_prompts_and_tool_results(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Same system prompt, task message, tool-result wrapping and order, call by call."""
    seen = {}
    for kind in LOOP_KINDS:
        run_id = new_run(sessions, specs(2, document_hash=f"sha256:{kind}-prompts"))
        agent = ScriptedAgent(responses=[ai("unused")])
        drive(kind, sessions, run_id, agent)
        seen[kind] = [conversation(c) for c in agent.seen]
    assert len(seen["harness"]) == 4
    assert seen["langgraph"] == seen["harness"]


def test_the_graph_binds_the_item_tools_and_no_side_effect_tool(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    bound = {}
    for kind in LOOP_KINDS:
        run_id = new_run(sessions, specs(1, document_hash=f"sha256:{kind}-tools"))
        agent = ScriptedAgent(responses=[ai("unused")])
        drive(kind, sessions, run_id, agent)
        assert agent.bound_tools, kind
        bound[kind] = bound_names(agent)
    assert bound["langgraph"] == bound["harness"] == item_tool_names()
    assert not bound["langgraph"] & RUN_OPERATIONS
    assert not any(t.side_effect for t in default_registry().for_context("item"))


class RunOperationAgent(FakeChatModel):
    """Calls the run-level `enqueue_approval` first, then saves the draft."""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        if any(isinstance(m, ToolMessage) for m in messages):
            call = {"id": f"s{len(messages)}", "name": "save_draft",
                    "args": {"draft": valid_draft()}}  # fmt: skip
        else:
            call = {"id": f"q{len(messages)}", "name": "enqueue_approval",
                    "args": {"draft_id": "1"}}  # fmt: skip
        message: AIMessage = ai(tool_calls=[call])
        return ChatResult(generations=[ChatGeneration(message=message)])


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_a_run_operation_the_model_asks_for_is_refused(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """The model's `enqueue_approval` goes to the registry in the item context and is
    refused; the one approval row is the harness's, after the save."""
    doc = f"sha256:{kind}-refused"
    run_id = new_run(sessions, specs(1, document_hash=doc))
    traces: list[ToolTrace] = []
    agent = RunOperationAgent(responses=[ai("unused")])
    drive(kind, sessions, run_id, agent, tool_tracers=(traces.append,))
    model_enqueues = [t for t in traces if t.tool == "enqueue_approval" and t.ctx == "item"]
    assert len(model_enqueues) == 1
    assert model_enqueues[0].ok is False and model_enqueues[0].refused is True
    assert [t.ctx for t in traces if t.tool == "save_draft"] == ["item"]
    assert rows(engine, Approval, doc) == 1
    assert states(engine, run_id) == ["pending_approval"]


def test_every_model_call_goes_through_the_model_client(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    run_id = new_run(sessions, specs(2, document_hash="sha256:lg-client"))
    traces: list[CallTrace] = []
    agent = ScriptedAgent(responses=[ai("unused")])
    drive("langgraph", sessions, run_id, agent, model_tracers=[traces.append])
    assert len(agent.seen) == 4
    assert len(traces) == len(agent.seen)
    assert {(t.role, t.method) for t in traces} == {("extract_vision", "chat_with_tools")}
    assert all(t.scope is not None and t.scope.run_id == run_id for t in traces)


# --- LangGraph's checkpointer ---------------------------------------------------------------


def test_the_graph_writes_its_checkpoints_to_the_given_saver(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    run_id = new_run(sessions, specs(1, document_hash="sha256:lg-saver"))
    memory = saver()
    drive("langgraph", sessions, run_id, ScriptedAgent(responses=[ai("unused")]),
          checkpointer=memory)  # fmt: skip
    assert list(memory.list(None)), "no checkpoint in the saver the graph was given"


def _kill_then_resume(
    engine: Engine, sessions: sessionmaker[Session], first: Any, second: Any, doc: str
) -> tuple[ScriptedAgent, int]:
    """Kill the item's second model call (its save, in flight), then run once more."""
    run_id = new_run(sessions, specs(1, document_hash=doc))
    agent = ScriptedAgent(responses=[ai("unused")])
    with pytest.raises(InjectedKill):
        drive("langgraph", sessions, run_id, agent, checkpointer=first,
              faults=FaultInjector(FaultPlan(kill_at_turn=2)))  # fmt: skip
    assert len(agent.seen) == 2
    assert states(engine, run_id) == ["running"]  # the claimed item waits for its resume
    drive("langgraph", sessions, run_id, agent, checkpointer=second)
    return agent, run_id


def test_a_resume_continues_from_the_checkpoint(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """With the same saver, the first step (the read) is not asked for again: the third call
    already carries its tool result, and the item takes 3 calls, not 4."""
    memory = saver()
    agent, run_id = _kill_then_resume(engine, sessions, memory, memory, "sha256:lg-resume")
    assert len(agent.seen) == 3
    assert any(isinstance(m, ToolMessage) for m in agent.seen[2])
    assert conversation(agent.seen[2]) == conversation(agent.seen[1])
    assert states(engine, run_id) == ["pending_approval"]
    assert rows(engine, Draft, "sha256:lg-resume") == 1


def test_without_the_checkpoint_the_item_starts_from_zero(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """The control: a new, empty saver resumes nothing, so the resume above comes from
    LangGraph's checkpointer."""
    agent, run_id = _kill_then_resume(engine, sessions, saver(), saver(), "sha256:lg-zero")
    assert len(agent.seen) == 4
    assert not any(isinstance(m, ToolMessage) for m in agent.seen[2])
    assert states(engine, run_id) == ["pending_approval"]


# --- the same limits ------------------------------------------------------------------------


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_the_item_step_limit_fails_the_item(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """One step allowed, two needed: the item fails `step_limit` (no crash, no draft)."""
    doc = f"sha256:{kind}-steps"
    run_id = new_run(sessions, specs(1, document_hash=doc))
    agent = ScriptedAgent(responses=[ai("unused")])
    limits = Limits(max_steps_item=1, backoff_base_s=0.001, backoff_max_s=0.001)
    outcomes = drive(kind, sessions, run_id, agent, limits=limits)
    assert [(o.state.value, o.reason) for o in outcomes] == [("failed", "step_limit")]
    assert len(agent.seen) == 1
    assert states(engine, run_id) == ["failed"]
    assert rows(engine, Draft, doc) == 0


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_a_run_limit_stops_the_run(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """Three steps for the run, six needed: the run is `stopped` with `run_step_limit`, and
    not every item reaches its draft."""
    run_id = new_run(sessions, specs(3, document_hash=f"sha256:{kind}-runlimit"))
    agent = ScriptedAgent(responses=[ai("unused")])
    limits = Limits(max_steps_run=3, backoff_base_s=0.001, backoff_max_s=0.001)
    drive(kind, sessions, run_id, agent, limits=limits)
    assert run_row(engine, run_id) == ("stopped", "run_step_limit")
    assert len(agent.seen) <= 3
    assert states(engine, run_id).count("pending_approval") < 3
