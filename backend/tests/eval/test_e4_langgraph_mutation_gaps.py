"""MKC-55 mutation pass (test agent, ruling A-55-7): gap tests for the survivors that matter.
Tier B: needs `langgraph` (see `tests.eval.langgraph_arm`: skipped without it, failed with
`MKC_TEST_LANGGRAPH=1`); the one pure test of E4's scoring sits in
`test_e4_langgraph_mutation_gaps_a.py` (tier A).

Where a test is parametrized over `harness` and `langgraph`, the `harness` case is today's
loop and shows the number the graph must match (the same limits, ruling A-55-3).
"""

from decimal import Decimal
from typing import Any

import pytest

from tests.eval.langgraph_arm import new_run, require_package, specs

require_package()  # before anything imports the arm

from langchain_core.messages import AIMessage, BaseMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from mkc.db.models import Run  # noqa: E402
from mkc.harness.faults import FaultPlan, load_fault_plans  # noqa: E402
from mkc.harness.limits import Limits  # noqa: E402
from tests.eval.test_e4_langgraph_arm import LOOP_KINDS, drive, run_row, states  # noqa: E402
from tests.eval.test_e4_runner import (  # noqa: E402
    E4_FILE,
    LIMITS,
    ScriptedAgent,
    items,
    make_client_factory,
)
from tests.models.fakes import FakeChatModel, ai  # noqa: E402

FAST = {"backoff_base_s": 0.001, "backoff_max_s": 0.001}


class SilentAgent(FakeChatModel):
    """Never calls a tool: every reply is text."""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        message: AIMessage = ai("no tool for you")
        return ChatResult(generations=[ChatGeneration(message=message)])


class ReadingAgent(FakeChatModel):
    """Calls `extract_text` every time; on an items-file run it answers `not_implemented`,
    a tool failure each time."""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        call = {"id": f"r{len(messages)}", "name": "extract_text", "args": {"page": 3}}
        message: AIMessage = ai(tool_calls=[call])
        return ChatResult(generations=[ChatGeneration(message=message)])


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_one_reprompt_then_malformed_output(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """`max_reprompts` 1: the reply without a call, one re-prompt, one more such reply, and
    the item fails `malformed_output` after 2 calls (survivor M16, `>` for `>=`)."""
    run_id = new_run(sessions, specs(1, document_hash=f"sha256:{kind}-silent"))
    agent = SilentAgent(responses=[ai("unused")])
    outcomes = drive(kind, sessions, run_id, agent)
    assert [(o.state.value, o.reason) for o in outcomes] == [("failed", "malformed_output")]
    assert len(agent.seen) == 2
    assert states(engine, run_id) == ["failed"]


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_tool_retries_end_the_item_after_max_retries_plus_one_failures(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """`max_retries_tool` 3: the fourth failed `extract_text` fails the item `tool_retries`
    (survivor M17, `>=` for `>`)."""
    run_id = new_run(sessions, specs(1, document_hash=f"sha256:{kind}-retries"))
    agent = ReadingAgent(responses=[ai("unused")])
    outcomes = drive(kind, sessions, run_id, agent)
    assert [(o.state.value, o.reason) for o in outcomes] == [
        ("failed", "tool_retries: extract_text")
    ]
    assert len(agent.seen) == LIMITS.max_retries_tool + 1


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_the_cost_limit_counts_every_items_cost(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """EUR 0.0009 for a run of two items, three calls' cost: the run stops `cost_limit`
    before item 2's second call, so the run's cost is summed over its items, each counted
    once (survivors M9, M14 and M22)."""
    run_id = new_run(sessions, specs(2, document_hash=f"sha256:{kind}-cost"))
    agent = ScriptedAgent(responses=[ai("unused")])
    limits = Limits(max_cost_eur=Decimal("0.0009"), **FAST)
    drive(kind, sessions, run_id, agent, limits=limits)
    assert run_row(engine, run_id) == ("stopped", "cost_limit")
    assert len(agent.seen) == 3


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_the_run_step_limit_counts_each_items_steps_once(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """Three steps for a run of two items: stopped before item 2's second call (survivor M9:
    one thread for the whole run counted the current item once per item)."""
    run_id = new_run(sessions, specs(2, document_hash=f"sha256:{kind}-steps2"))
    agent = ScriptedAgent(responses=[ai("unused")])
    drive(kind, sessions, run_id, agent, limits=Limits(max_steps_run=3, **FAST))
    assert run_row(engine, run_id) == ("stopped", "run_step_limit")
    assert len(agent.seen) == 3


def test_each_item_has_its_own_checkpoint_thread(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """One thread per run and item (survivor M9)."""
    from langgraph.checkpoint.memory import InMemorySaver

    run_id = new_run(sessions, specs(2, document_hash="sha256:lg-threads"))
    saver = InMemorySaver()
    drive("langgraph", sessions, run_id, ScriptedAgent(responses=[ai("unused")]),
          checkpointer=saver)  # fmt: skip
    threads = {c.config["configurable"]["thread_id"] for c in saver.list(None)}
    assert len(threads) == 2, threads


# --- E4 ------------------------------------------------------------------------------------


def _report(sessions: sessionmaker[Session], plans: dict[str, FaultPlan]) -> dict[str, Any]:
    from mkc.eval.e4 import run_e4

    _, make_client = make_client_factory()
    return run_e4(sessions=sessions, make_client=make_client, items=items(), plans=plans,
                  limits=LIMITS, langgraph=True)  # fmt: skip


def test_the_langgraph_arm_resumes_from_the_first_process_checkpoints(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Ruling A-55-9: one saver serves both processes of the arm. A kill at MK-1's save (call
    2) then costs one lost call, not a restart of MK-1: 7 steps, as the harness loop's resume
    from its turn rows (survivor M27b, a new saver per process: 8)."""
    plans = {"no_faults": load_fault_plans(E4_FILE)["no_faults"],
             "early_kill": FaultPlan(kill_at_turn=2)}  # fmt: skip
    report = _report(sessions, plans)
    arms = report["arms"]["early_kill"]
    assert arms["langgraph"]["attempts"] == 2
    assert arms["full"]["steps"] == 7
    assert arms["langgraph"]["steps"] == 7
    assert arms["langgraph"]["completed"] == 3


def test_the_langgraph_arms_run_is_stored_in_full_mode(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Ruling A-55-16: its tools and durable queue are full mode's (survivor M28)."""
    report = _report(sessions, {"no_faults": load_fault_plans(E4_FILE)["no_faults"]})
    with Session(engine) as session:
        run = session.get_one(Run, report["arms"]["no_faults"]["langgraph"]["run_id"])
        assert run.mode == "full"


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_a_step_after_a_resume_resets_the_resume_count(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """A resume counts one attempt without progress; the next step is progress and sets it
    back to 0, so `max_resumes_item` counts only resumes in a row that made no step
    (survivor M15)."""
    from langgraph.checkpoint.memory import InMemorySaver

    from mkc.db.models import Item
    from mkc.harness.faults import FaultInjector, InjectedKill

    run_id = new_run(sessions, specs(1, document_hash=f"sha256:{kind}-progress"))
    agent, saver = ScriptedAgent(responses=[ai("unused")]), InMemorySaver()
    with pytest.raises(InjectedKill):
        drive(kind, sessions, run_id, agent, checkpointer=saver,
              faults=FaultInjector(FaultPlan(kill_at_turn=2)))  # fmt: skip
    drive(kind, sessions, run_id, agent, checkpointer=saver)
    assert states(engine, run_id) == ["pending_approval"]
    with Session(engine) as session:
        (item,) = session.query(Item).filter(Item.run_id == run_id).all()
        assert item.attempts_without_progress == 0


@pytest.mark.parametrize("kind", LOOP_KINDS)
def test_a_run_limit_hit_between_items_claims_no_item(
    engine: Engine, sessions: sessionmaker[Session], kind: str
) -> None:
    """Two steps for a run of two items: the limit is hit after item 1, before the claim, so
    item 2 stays `queued` (survivor M21: claimed, then stopped inside the graph, `running`)."""
    run_id = new_run(sessions, specs(2, document_hash=f"sha256:{kind}-claim"))
    agent = ScriptedAgent(responses=[ai("unused")])
    drive(kind, sessions, run_id, agent, limits=Limits(max_steps_run=2, **FAST))
    assert run_row(engine, run_id) == ("stopped", "run_step_limit")
    assert states(engine, run_id) == ["pending_approval", "queued"]
    assert len(agent.seen) == 2
