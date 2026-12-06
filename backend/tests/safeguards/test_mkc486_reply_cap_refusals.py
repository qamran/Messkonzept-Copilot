"""MKC-486 (PR #468 review notes 1 and 2; coordinator rulings H1 and H2): the per-reply cap's
refusals are counted everywhere, and their trace path is tested.

Pinned:

- item 1 (H1): E9 has one refusal set with the harness. `mkc.eval.e9.REFUSALS` equals
  `mkc.harness.tools.REFUSALS` (imported or derived from it), so a new refusal code is
  counted by E9 without a second edit; `trajectory(...).refused` counts every code of the
  harness's set, `reply_call_cap` among them, also on the turns a real capped run stores;
- item 2 (H2): a `reply_call_cap` refusal reaches `run_log` through the worker's real
  `Tracer.span_tool` (no fake tracer), hooked into the registry the way `execute_run` builds
  it (`default_registry(tool_tracers)`): one `tool` row per call beyond the cap, with the
  call's tool name, `ok=False`, `error="reply_call_cap"`, `detail.refused` true, `ctx`
  `item`, and the item's id and step. The item 2 tests are guards (green on today's code,
  the review's probe proved the path); red-first for them is a sabotage run recorded in the
  lane file.
"""

from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Turn
from mkc.harness.checkpoint import stored_result
from mkc.harness.limits import Limits
from mkc.harness.loop import process_run
from mkc.harness.registry import default_registry
from mkc.harness.tools import REFUSALS
from mkc.observability.trace import Tracer
from tests.eval.bench import module
from tests.harness.conftest import make_run
from tests.harness.test_loop import Tools, call, client_for
from tests.models.fakes import ai, fake
from tests.observability.test_trace import rows

CODE = "reply_call_cap"
CAP = 2
CALLS = 5  # one reply of five calls: two run, three are refused on the cap


def turn(name: str, error: str | None = None) -> dict[str, Any]:
    """One stored turn with one tool call and its result (the shape of `test_e9.turn`)."""
    call_id = f"call_{name}"
    result = {
        "ok": error is None,
        "data": {} if error is None else None,
        "error": None if error is None else {"code": error, "message": "x"},
    }
    return {
        "assistant": {"role": "assistant", "content": "", "images": [], "tool_call_id": None,
                      "tool_calls": [{"id": call_id, "name": name, "args": {}}]},
        "tool_results": [{"name": name, "result": result, "tool_call_id": call_id}],
        "cost_eur": Decimal("0.001"),
    }  # fmt: skip


# --- item 1: one refusal set -----------------------------------------------------------------


def test_e9_has_the_harness_refusal_set() -> None:
    """H1: the two sets are the same, so a code added to the harness's set is an E9 refusal
    too without a second edit."""
    assert set(module("e9").REFUSALS) == set(REFUSALS)


@pytest.mark.parametrize("code", sorted(REFUSALS))
def test_e9_counts_every_refusal_code_of_the_harness(code: str) -> None:
    turns = [turn("extract_text"), turn("extract_text", code), turn("save_draft")]
    assert module("e9").trajectory(turns).refused == 1


def test_e9_counts_reply_call_cap_refusals() -> None:
    """Three calls beyond the cap are three refusals; their arguments were valid, and the
    item still completed on its save."""
    turns = [turn("extract_text"), *[turn("extract_text", CODE)] * 3, turn("save_draft")]
    t = module("e9").trajectory(turns)
    assert t.refused == 3
    assert t.valid_args_rate == 1.0
    assert t.completed is True


def test_e9_counts_a_refusal_on_the_first_and_the_last_call() -> None:
    """Mutation gap (M5): every call counts, the first one too (and the last one)."""
    turns = [turn("fetch_document", "tool_not_allowed"), turn("extract_text"),
             turn("extract_text", CODE)]  # fmt: skip
    assert module("e9").trajectory(turns).refused == 2


def test_e9_does_not_count_other_errors_as_refusals() -> None:
    """A guard: only the harness's refusal codes count, not every failed call."""
    turns = [turn("extract_text", "invalid_args"), turn("extract_text", "tool_failed")]
    assert module("e9").trajectory(turns).refused == 0


# --- a real capped run -----------------------------------------------------------------------


def capped_run(engine: Engine, tracer: Tracer | None, *, real_registry: bool) -> int:
    """One run through `process_run`: one item, one step, one reply of `CALLS` calls with a
    cap of `CAP`. With `real_registry`, the registry is `default_registry` with the tracer's
    tool hook, as `execute_run` builds it from the executor's hooks; else the loop tests'
    `Tools` registry."""
    run_id, _ = make_run(engine, "queued")
    hooks = (tracer.span_tool,) if tracer is not None else ()
    registry = default_registry(hooks) if real_registry else Tools().registry(tracers=hooks)
    model = fake(ai(tool_calls=[call("extract_text", f"r{i}", page=3) for i in range(CALLS)]))
    if tracer is not None:
        tracer.start_run(run_id)
    with Session(engine) as session:
        process_run(run_id, session=session, client=client_for(model), registry=registry,
                    limits=Limits(max_steps_item=1, max_calls_reply=CAP),
                    sleep=lambda seconds: False)  # fmt: skip
    return run_id


class NoBlobs:
    def get(self, ref: str) -> bytes:
        raise AssertionError(f"a refusal's result went to a blob: {ref}")


def stored_turns(engine: Engine, run_id: int) -> list[dict[str, Any]]:
    """The run's turns as `e9.trajectory` reads them (`mkc.eval.runner` resolves them the
    same way), every result inline."""
    with Session(engine) as session:
        found = session.scalars(select(Turn).order_by(Turn.item_id, Turn.number)).all()
        return [
            {"assistant": t.assistant, "cost_eur": t.cost_eur,
             "tool_results": [{**e, "result": stored_result(e, NoBlobs())}  # type: ignore[arg-type]
                              for e in t.tool_results or []]}
            for t in found
        ]  # fmt: skip


def test_e9_counts_the_refusals_a_real_capped_run_stores(engine: Engine) -> None:
    run_id = capped_run(engine, None, real_registry=False)
    turns = stored_turns(engine, run_id)
    t = module("e9").trajectory(turns)
    assert t.calls == CALLS
    assert t.refused == CALLS - CAP


# --- item 2: the refusal's trace in run_log --------------------------------------------------


def test_a_reply_call_cap_refusal_reaches_run_log_through_the_real_tracer(
    engine: Engine,
) -> None:
    """H2: the worker's `Tracer` (a `run_log` row per hook call, its own short session) on the
    registry `execute_run` builds; the rows are read back from the lane database."""
    tracer = Tracer(sessionmaker(bind=engine))
    run_id = capped_run(engine, tracer, real_registry=True)
    tools = [r for r in rows(engine, run_id) if r.kind == "tool"]
    assert len(tools) == CALLS
    refused = [r for r in tools if r.error == CODE]
    assert len(refused) == CALLS - CAP
    item_ids = {r.item_id for r in tools}
    steps = {r.step for r in tools}
    assert len(item_ids) == 1 and None not in item_ids
    assert len(steps) == 1 and None not in steps  # one reply: one step
    for row in refused:
        assert row.name == "extract_text"
        assert row.ok is False
        assert row.detail is not None
        assert row.detail["refused"] is True
        assert row.detail["ctx"] == "item"
        assert row.detail["cached"] is False
    assert all(r.error != CODE for r in tools[:CAP])  # the first CAP calls ran


def test_the_refusal_rows_follow_the_calls_that_ran(engine: Engine) -> None:
    """The calls beyond the cap are the last ones of the reply: their rows come after the
    rows of the calls that ran, in call order."""
    tracer = Tracer(sessionmaker(bind=engine))
    run_id = capped_run(engine, tracer, real_registry=False)
    tools = [r for r in rows(engine, run_id) if r.kind == "tool"]
    assert [r.error for r in tools] == [None] * CAP + [CODE] * (CALLS - CAP)
    assert [r.ok for r in tools] == [True] * CAP + [False] * (CALLS - CAP)
