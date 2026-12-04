"""MKC-32 (E4, harness vs baseline): red tests for `mkc.eval.e4.run_e4` (lane A, wave 11).

No live call (coordinator ruling 1): the work is three synthetic items, answered by
`ScriptedAgent`, a fake chat model behind a real `ModelClient` that decides each reply from
the conversation it is sent, not from its position, so it answers right after a kill, a
restart from zero, a re-prompt and a timed-out tool result:

- no tool result in the conversation yet: read the page (`extract_text`, which answers
  `not_implemented` on an items-file run, a tool result like any other);
- else: save the draft.

So each item takes two model calls, each costing `STEP_COST` (100 input and 20 output tokens
at the test prices of `tests.harness.test_loop.config`).

The guard tests (green) run each plan of `backend/data/e4_faults.yaml` through today's
`execute_run` with a `run_log` tracer and pin the numbers the red tests expect, so a red test
can't be red because of the fixture.
"""

from collections.abc import Callable, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Run, RunLog, Turn
from mkc.harness.faults import FaultInjector, FaultPlan, InjectedKill, load_fault_plans
from mkc.harness.limits import Limits
from mkc.harness.runner import execute_run
from mkc.harness.start import ItemSpec
from mkc.models.client import ModelClient
from mkc.observability.trace import Tracer
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import config
from tests.models.fakes import FakeChatModel, ai

E4_FILE = Path(__file__).resolve().parents[2] / "data" / "e4_faults.yaml"
FAULT_TYPES = ("tool_timeout", "rate_limit", "malformed", "kill_at_turn", "kill_during_approval")
KILLS = ("kill_at_turn", "kill_during_approval")
MODES = ("full", "baseline")
STEP_COST = 0.0003  # EUR per model call (tests.harness.test_loop.STEP_COST)
N_ITEMS = 3

ARM_FIELDS = {
    "run_id",
    "completed",
    "completion_rate",
    "steps",
    "cost_eur",
    "wall_s",
    "attempts",
    "faults_injected",
    "repeated_side_effects",
    "recovery_s",
}
"""The pinned fields of one arm in one mode (`report["arms"][plan][mode]`). `steps` are the
turns of every process of the arm: each model call that reached the client (the billed, lost
in-flight turn of a kill included) plus each injected malformed reply. `cost_eur` is the cost
of those calls. `repeated_side_effects` counts the saves of a concept key beyond its first
(the ok `save_draft` and `enqueue_approval` rows in `run_log` beyond the first per item, in
both modes; the coordinator's ruling on PR #430), decision 60. `recovery_s` is a float >= 0 in every
fault arm (how long the run took to recover from its fault; the development agent defines it
in the decision log) and None in `no_faults`."""

OVERHEAD_FIELDS = {"time_s", "cost_eur", "steps"}
"""The no-fault arm's overhead, full minus baseline (`report["overhead"]`)."""


# --- the scripted fake -------------------------------------------------------------------


class ScriptedAgent(FakeChatModel):
    """Reads the page, then saves the draft; decided from the conversation it is sent."""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        if any(isinstance(m, ToolMessage) for m in messages):
            n = len(messages)  # from the conversation, so a recording keys the same in every arm
            call = {"id": f"s{n}", "name": "save_draft", "args": {"draft": valid_draft()}}
        else:
            call = {"id": f"r{len(messages)}", "name": "extract_text", "args": {"page": 3}}
        message: AIMessage = ai(tool_calls=[call])
        return ChatResult(generations=[ChatGeneration(message=message)])


def make_client_factory() -> tuple[ScriptedAgent, Callable[[Sequence[Any]], ModelClient]]:
    """One scripted agent for every call, and a factory that keeps the tracers it is given
    (the runner's `run_log` tracer; `tests.harness.test_loop.client_for` drops them)."""
    agent = ScriptedAgent(responses=[ai("unused")])

    def make_client(tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(config(), lambda provider, name, timeout: agent, mode="live",
                           tracers=list(tracers))  # fmt: skip

    return agent, make_client


def items(n: int = N_ITEMS) -> list[ItemSpec]:
    return [
        ItemSpec(concept_key=f"MK-{k}", document_hash="sha256:e4doc",
                 task={"operator": "Stadtwerke Musterstadt", "concept_key": f"MK-{k}",
                       "region": "page 3"})
        for k in range(1, n + 1)
    ]  # fmt: skip


LIMITS = Limits(max_steps_item=6, backoff_base_s=0.001, backoff_max_s=0.001)
"""The rate-limit arm backs off for a millisecond, not the default 2 s."""


# --- guards: the fixture on today's harness (green) ----------------------------------------


def _new_run(sessions: sessionmaker[Session], mode: str) -> int:
    with sessions.begin() as session:
        run = Run(state="running", mode=mode)
        session.add(run)
        session.flush()
        session.add_all(
            Item(run_id=run.id, concept_key=s.concept_key, document_hash=s.document_hash,
                 task=s.task, state="queued")
            for s in items()
        )  # fmt: skip
        return run.id


def _drive(sessions: sessionmaker[Session], mode: str, plan: FaultPlan) -> tuple[int, int]:
    """Run one plan by hand: one process with the plan, after a kill one more without it.
    Returns the run id and the number of processes."""
    _, make_client = make_client_factory()
    tracer = Tracer(sessions)
    run_id = _new_run(sessions, mode)
    injector, attempts = FaultInjector(plan), 0
    while True:
        attempts += 1
        try:
            with sessions() as session:
                execute_run(run_id, session=session, sessions=sessions,
                            client=make_client([tracer.span_model]), limits=LIMITS,
                            tool_tracers=(tracer.span_tool,), faults=injector,
                            sleep=lambda s: False)  # fmt: skip
            return run_id, attempts
        except InjectedKill:
            assert attempts == 1, "a fault fires once per process"
            injector = FaultInjector(FaultPlan())  # a new process, no fault


def _logged(engine: Engine, run_id: int) -> tuple[int, int, float]:
    """Model calls, ok `save_draft` calls and the cost from `run_log`."""
    with Session(engine) as session:
        model, cost = session.execute(
            select(func.count(RunLog.id), func.coalesce(func.sum(RunLog.cost_eur), 0)).where(
                RunLog.run_id == run_id, RunLog.kind == "model"
            )
        ).one()
        saves = session.scalar(
            select(func.count(RunLog.id)).where(
                RunLog.run_id == run_id, RunLog.kind == "tool", RunLog.name == "save_draft",
                RunLog.ok.is_(True),
            )
        )  # fmt: skip
        return model, saves or 0, float(cost)


def _item_states(engine: Engine, run_id: int) -> list[str]:
    with Session(engine) as session:
        return list(
            session.scalars(select(Item.state).where(Item.run_id == run_id).order_by(Item.id))
        )


# (plan, mode) -> (processes, model calls in run_log, ok save_draft rows in run_log)
EXPECTED = {
    ("no_faults", "full"): (1, 6, 3),
    ("no_faults", "baseline"): (1, 6, 3),
    ("tool_timeout", "full"): (1, 6, 3),
    ("tool_timeout", "baseline"): (1, 6, 3),
    ("rate_limit", "full"): (1, 6, 3),  # the injected 429 never reaches the client
    ("rate_limit", "baseline"): (1, 6, 3),
    ("malformed", "full"): (1, 6, 3),  # the injected reply never reaches the client
    ("malformed", "baseline"): (1, 6, 3),
    ("kill_at_turn", "full"): (2, 7, 3),  # call 3 is billed and lost, then redone
    ("kill_at_turn", "baseline"): (2, 9, 4),  # 3 calls, then all 6 again: MK-1 saved twice
    ("kill_during_approval", "full"): (2, 6, 3),  # MK-1's draft is kept
    ("kill_during_approval", "baseline"): (2, 8, 4),  # MK-1 extracted and saved again
}


@pytest.mark.parametrize(("plan_name", "mode"), sorted(EXPECTED))
def test_the_fixture_completes_every_plan_on_todays_harness(
    engine: Engine, sessions: sessionmaker[Session], plan_name: str, mode: str
) -> None:
    plan = load_fault_plans(E4_FILE)[plan_name]
    run_id, attempts = _drive(sessions, mode, plan)
    model, saves, cost = _logged(engine, run_id)
    assert (attempts, model, saves) == EXPECTED[(plan_name, mode)]
    assert cost == pytest.approx(model * STEP_COST)
    assert _item_states(engine, run_id) == ["pending_approval"] * N_ITEMS


def test_the_malformed_reply_is_a_turn_row_in_full(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    run_id, _ = _drive(sessions, "full", load_fault_plans(E4_FILE)["malformed"])
    with Session(engine) as session:
        turns = session.scalar(
            select(func.count(Turn.id))
            .join(Item, Turn.item_id == Item.id)
            .where(Item.run_id == run_id)
        )
    assert turns == 7  # six calls plus the injected reply


# --- red: `run_e4` ----------------------------------------------------------------------


def run(sessions: sessionmaker[Session], **kw: Any) -> dict[str, Any]:
    from mkc.eval.e4 import run_e4

    _, make_client = make_client_factory()
    plans = kw.pop("plans", None) or load_fault_plans(E4_FILE)
    return run_e4(sessions=sessions, make_client=make_client, items=items(), plans=plans,
                  limits=kw.pop("limits", LIMITS), **kw)  # fmt: skip


@pytest.fixture
def report(engine: Engine, sessions: sessionmaker[Session]) -> dict[str, Any]:
    return run(sessions)


def arm(report: dict[str, Any], plan: str, mode: str) -> dict[str, Any]:
    return report["arms"][plan][mode]


def test_every_plan_runs_in_both_modes(report: dict[str, Any]) -> None:
    assert report["suite"] == "e4"
    assert set(report["arms"]) == {"no_faults", *FAULT_TYPES}
    for plan in report["arms"]:
        assert set(report["arms"][plan]) == set(MODES), plan
        for mode in MODES:
            assert set(arm(report, plan, mode)) >= ARM_FIELDS, (plan, mode)


def test_the_report_has_the_mkc31_header(report: dict[str, Any]) -> None:
    """The keys `mkc.eval.report.markdown` reads and every MKC-31 and E8 report carries."""
    assert isinstance(report["split"], str)
    assert isinstance(report["models"], list) and report["models"], report["models"]
    assert isinstance(report["prompt_versions"], list)
    assert report["set_sizes"]["items"] == N_ITEMS
    assert report["model_mode"] == "live"  # the fake client's mode; `scripted` when committed
    total = sum(float(a["cost_eur"]) for modes in report["arms"].values() for a in modes.values())
    assert float(report["spend_eur"]) == pytest.approx(total)


def test_one_case_per_arm_and_mode_and_full_passes(report: dict[str, Any]) -> None:
    """`cases` (for `markdown` and `regressions`): key `<plan>:<mode>`, `passed` a bool; a
    full case passes when every item completed and nothing was repeated."""
    cases = {c["key"]: c for c in report["cases"]}
    assert set(cases) == {f"{p}:{m}" for p in ("no_faults", *FAULT_TYPES) for m in MODES}
    for case in cases.values():
        assert isinstance(case["passed"], bool), case["key"]
    for plan in ("no_faults", *FAULT_TYPES):
        assert cases[f"{plan}:full"]["passed"] is True, plan


def test_each_arm_is_its_own_run_in_its_mode_with_the_same_items(
    engine: Engine, report: dict[str, Any]
) -> None:
    ids = []
    with Session(engine) as session:
        for plan in report["arms"]:
            for mode in MODES:
                run_id = arm(report, plan, mode)["run_id"]
                ids.append(run_id)
                assert session.get_one(Run, run_id).mode == mode, (plan, mode)
                keys = session.scalars(
                    select(Item.concept_key).where(Item.run_id == run_id).order_by(Item.id)
                )
                assert list(keys) == ["MK-1", "MK-2", "MK-3"], (plan, mode)
    assert len(set(ids)) == len(ids) == 2 * (1 + len(FAULT_TYPES))


def test_the_no_fault_arm_reports_the_overhead_full_minus_baseline(report: dict[str, Any]) -> None:
    for mode in MODES:
        a = arm(report, "no_faults", mode)
        assert a["steps"] == 6, mode
        assert float(a["cost_eur"]) == pytest.approx(6 * STEP_COST), mode
        assert a["completion_rate"] == 1.0 and a["completed"] == N_ITEMS, mode
        assert a["faults_injected"] == 0 and a["attempts"] == 1, mode
        assert a["repeated_side_effects"] == 0, mode
        assert a["recovery_s"] is None, mode  # nothing to recover from
        assert isinstance(a["wall_s"], float) and a["wall_s"] >= 0, mode
    overhead = report["overhead"]
    assert set(overhead) >= OVERHEAD_FIELDS
    assert overhead["steps"] == 0
    assert float(overhead["cost_eur"]) == pytest.approx(0.0)
    full, base = (arm(report, "no_faults", m)["wall_s"] for m in MODES)
    assert overhead["time_s"] == pytest.approx(full - base, abs=1e-3)  # from the reported wall_s


def test_each_fault_is_injected_once_every_item_completes_and_recovers(
    report: dict[str, Any],
) -> None:
    for plan in FAULT_TYPES:
        for mode in MODES:
            a = arm(report, plan, mode)
            assert a["faults_injected"] == 1, (plan, mode)
            assert a["completed"] == N_ITEMS and a["completion_rate"] == 1.0, (plan, mode)
            assert a["attempts"] == (2 if plan in KILLS else 1), (plan, mode)
            assert isinstance(a["recovery_s"], float) and a["recovery_s"] >= 0, (plan, mode)


def test_repeated_side_effects_are_0_for_full_and_the_lost_save_for_baseline(
    report: dict[str, Any],
) -> None:
    """MK-1 was saved before a kill; baseline extracts and saves it again (decision 60). A
    fault inside the process repeats nothing in either mode. The count is measured from
    `run_log` in both modes and holds the repeated approval enqueues too (the coordinator's
    ruling on PR #430; changed by the development agent): at `kill_at_turn` MK-1 was already
    queued when the process died, so baseline repeats its save and its enqueue; at
    `kill_during_approval` the process died before the enqueue, so only the save repeats."""
    repeats = {"kill_at_turn": 2, "kill_during_approval": 1}
    assert set(repeats) == set(KILLS)
    for plan in FAULT_TYPES:
        assert arm(report, plan, "full")["repeated_side_effects"] == 0, plan
        expected = repeats.get(plan, 0)
        assert arm(report, plan, "baseline")["repeated_side_effects"] == expected, plan


# plan -> (full, baseline) model calls; steps add the injected malformed reply
CALLS = {
    "tool_timeout": (6, 6),  # the timed-out read is answered
    "rate_limit": (6, 6),  # the 429 never reaches the client
    "malformed": (6, 6),
    "kill_at_turn": (7, 9),  # the lost in-flight call is billed
    "kill_during_approval": (6, 8),
}


def test_steps_and_cost_count_every_process(report: dict[str, Any]) -> None:
    """Cost counts every billed call of every process, the lost in-flight turn included."""
    for plan, calls in CALLS.items():
        for mode, n in zip(MODES, calls, strict=True):
            a = arm(report, plan, mode)
            assert float(a["cost_eur"]) == pytest.approx(n * STEP_COST), (plan, mode)
            assert a["steps"] == n + (plan == "malformed"), (plan, mode)


def test_a_subset_of_plans_runs_with_the_no_fault_arm(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    plans = load_fault_plans(E4_FILE)
    report = run(sessions, plans={k: plans[k] for k in ("no_faults", "kill_at_turn")})
    assert set(report["arms"]) == {"no_faults", "kill_at_turn"}


def test_the_no_fault_arm_is_required(engine: Engine, sessions: sessionmaker[Session]) -> None:
    """The overhead is measured on the no-fault arm: without it there is nothing to report."""
    with pytest.raises(ValueError, match="no_faults"):
        run(sessions, plans={"kill_at_turn": FaultPlan(kill_at_turn=3)})


def test_the_chart_rows_hold_one_row_per_arm_and_mode(report: dict[str, Any]) -> None:
    from mkc.eval.e4 import CHART_COLUMNS

    rows = report["chart"]
    assert len(rows) == 2 * (1 + len(FAULT_TYPES))
    assert {(r["arm"], r["mode"]) for r in rows} == {
        (p, m) for p in ("no_faults", *FAULT_TYPES) for m in MODES
    }
    for row in rows:
        assert list(row) == list(CHART_COLUMNS)
        a = arm(report, row["arm"], row["mode"])
        assert row["repeated_side_effects"] == a["repeated_side_effects"]
        assert row["completion_rate"] == a["completion_rate"]


def test_decimal_free_json(report: dict[str, Any]) -> None:
    """The report is plain JSON (no `Decimal`), so `write_report` can dump it."""
    import json

    json.dumps(report)
    assert not isinstance(report["spend_eur"], Decimal)
