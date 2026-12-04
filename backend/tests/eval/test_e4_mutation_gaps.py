"""MKC-32 (E4): the test agent's gap tests from the mutation pass (lane A, wave 11).

Each test kills a hand mutant the acceptance and development tests let live (the lane file,
"Mutation pass (MKC-32)"). No model call: the scripted fake of `test_e4_runner`.
"""

from collections.abc import Sequence
from typing import Any

from langchain_core.messages import BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import RunLog
from mkc.harness.faults import FaultPlan
from mkc.models.client import ModelClient
from tests.eval.test_e4_runner import LIMITS, STEP_COST, ScriptedAgent, items, run
from tests.harness.test_loop import config
from tests.models.fakes import ai


def test_max_eur_reached_exactly_starts_no_further_arm(sessions: sessionmaker[Session]) -> None:
    """`--max-eur` stops once the arms so far have cost *that much*: two arms of six calls
    cost exactly 0.0036, so with `max_eur` 0.0036 the third arm does not start (M8: `>`)."""
    plans = {"no_faults": FaultPlan(), "malformed": FaultPlan(malformed_at=1)}
    report = run(sessions, plans=plans, max_eur=round(2 * 6 * STEP_COST, 6))
    assert [(p, m) for p, modes in report["arms"].items() for m in modes] == [
        ("no_faults", "full"),
        ("no_faults", "baseline"),
    ]
    assert report["not_run"] == ["malformed:full", "malformed:baseline"]


def test_a_baseline_arm_that_repeats_a_side_effect_fails_its_case(
    sessions: sessionmaker[Session],
) -> None:
    """A case passes only with no repeated side effect: baseline at `kill_at_turn` completes
    every item and its fault fired, but saves and queues MK-1 twice (M18)."""
    plans = {"no_faults": FaultPlan(), "kill_at_turn": FaultPlan(kill_at_turn=3)}
    report = run(sessions, plans=plans)
    base = report["arms"]["kill_at_turn"]["baseline"]
    assert (base["completed"], base["faults_injected"], base["repeated_side_effects"]) == (3, 1, 2)
    cases = {c["key"]: c["passed"] for c in report["cases"]}
    assert cases["kill_at_turn:baseline"] is False
    assert cases["kill_at_turn:full"] is True


class _FirstSaveRefused(ScriptedAgent):
    """Reads the page, sends a `save_draft` with a broken draft (refused: `invalid_args`),
    then the valid one."""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        results = sum(isinstance(m, ToolMessage) for m in messages)
        if results != 1:
            return super()._generate(messages, *args, **kwargs)
        self.seen.append(list(messages))
        call = {"id": f"b{len(messages)}", "name": "save_draft", "args": {"draft": {}}}
        return ChatResult(generations=[ChatGeneration(message=ai(tool_calls=[call]))])


def test_a_refused_save_is_not_a_repeated_side_effect(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Only ok `save_draft` rows count (M3): each item has one refused save in `run_log`
    before its ok save, and no repeated side effect in either mode."""
    from mkc.eval.e4 import run_e4

    agent = _FirstSaveRefused(responses=[ai("unused")])

    def make_client(tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(config(), lambda provider, name, timeout: agent, mode="live",
                           tracers=list(tracers))  # fmt: skip

    report = run_e4(sessions=sessions, make_client=make_client, items=items(),
                    plans={"no_faults": FaultPlan()}, limits=LIMITS)  # fmt: skip
    with Session(engine) as session:
        refused = session.scalar(
            select(func.count(RunLog.id)).where(
                RunLog.kind == "tool", RunLog.name == "save_draft", RunLog.ok.is_(False)
            )
        )
    assert refused == 6  # one per item, in each mode
    for mode in ("full", "baseline"):
        a = report["arms"]["no_faults"][mode]
        assert (a["completed"], a["saves"], a["repeated_saves"]) == (3, 3, 0), mode
        assert a["repeated_side_effects"] == 0, mode
