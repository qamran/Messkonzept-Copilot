"""MKC-437 item 1 (coordinator ruling 2; PR #435 notes 2 and 6): the per-reply cap lives in
`Limits`, and a call beyond it has its own error code and its own `ToolTrace`.

Pinned:

- `Limits.max_calls_reply: int`, default 8 (the default of `Settings.item_max_calls_per_reply`);
  `Limits.from_settings(settings)` copies `settings.item_max_calls_per_reply`; a value below 1
  is refused (`ValueError`), like the other limits;
- `run_item` and `process_run` take the cap from `limits.max_calls_reply`; nothing reads
  `MKC_ITEM_MAX_CALLS_PER_REPLY` from the environment on the way (no `get_settings()`);
- the tool error code `reply_call_cap` (in `mkc.harness.tools.ErrorCode`, counted in
  `REFUSALS`): the answer to every call beyond the cap; the call still never runs;
- each such call is a `ToolTrace` sent to the registry's tool tracers (the worker's
  `run_log` hooks), with `ok=False`, `error_code="reply_call_cap"`, `refused=True`, its tool
  name, `ctx="item"` and the item's run id, item id and step.

Whether `run_item` keeps a `max_calls_reply` argument is left to the development agent; these
tests pass none.
"""

from typing import Any, get_args

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mkc.config import Settings
from mkc.harness.limits import Limits
from mkc.harness.loop import ItemOutcome, process_run, run_item
from mkc.harness.states import ItemState
from mkc.harness.tools import REFUSALS, ErrorCode, ToolError, ToolTrace
from tests.harness.test_loop import SAVE, Tools, call, client_for, start, turns
from tests.models.fakes import FakeChatModel, ai, fake

CODE = "reply_call_cap"


def reads(n: int) -> list[dict[str, Any]]:
    return [call("extract_text", f"r{i}", page=3) for i in range(n)]


def run(
    engine: Engine, item_id: int, model: FakeChatModel, tools: Tools, traces: list[ToolTrace],
    limits: Limits,
) -> ItemOutcome:  # fmt: skip
    with Session(engine) as session:
        return run_item(item_id, session=session, client=client_for(model),
                        registry=tools.registry((traces.append,)), limits=limits)  # fmt: skip


@pytest.fixture
def no_env_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    """The environment says 1; a cap read from it (not from `Limits`) shows up at once. And
    the loop must not build settings of its own for the cap."""
    import mkc.harness.loop

    def no_settings() -> Any:
        raise AssertionError("the loop read the settings: the cap comes from Limits")

    monkeypatch.setenv("MKC_ITEM_MAX_CALLS_PER_REPLY", "1")
    monkeypatch.setattr(mkc.harness.loop, "get_settings", no_settings, raising=False)


# --- the field -----------------------------------------------------------------------------


def test_the_limit_defaults_to_the_settings_default() -> None:
    default = Settings.model_fields["item_max_calls_per_reply"].default
    assert default == 8
    assert Limits().max_calls_reply == default


def test_from_settings_copies_the_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MKC_ITEM_MAX_CALLS_PER_REPLY", "5")
    settings = Settings()
    assert Limits.from_settings(settings).max_calls_reply == 5


@pytest.mark.parametrize("bad", [0, -1])
def test_a_cap_below_one_is_refused(bad: int) -> None:
    with pytest.raises(ValueError, match="max_calls_reply"):
        Limits(max_calls_reply=bad)


# --- the loop takes the cap from Limits ----------------------------------------------------


@pytest.mark.usefixtures("no_env_cap")
def test_run_item_takes_the_cap_from_limits_not_the_environment(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    tools = Tools()
    traces: list[ToolTrace] = []
    run(engine, item_id, fake(ai(tool_calls=reads(3))), tools, traces,
        Limits(max_steps_item=1, max_calls_reply=3))  # fmt: skip
    assert [(t.ok, t.error_code) for t in traces] == [(True, None)] * 3


@pytest.mark.usefixtures("no_env_cap")
def test_process_run_takes_the_cap_from_limits_too(engine: Engine) -> None:
    """The worker's path: `execute_run` hands the executor's `Limits.from_settings(settings)`
    to `process_run`, with no cap argument."""
    run_id, _ = start(engine)
    traces: list[ToolTrace] = []
    with Session(engine) as session:
        process_run(run_id, session=session, client=client_for(fake(ai(tool_calls=reads(4)))),
                    registry=Tools().registry((traces.append,)),
                    limits=Limits(max_steps_item=1, max_calls_reply=2))  # fmt: skip
    assert [t.error_code for t in traces] == [None, None, CODE, CODE]


# --- the refusal: its own code, and a ToolTrace ---------------------------------------------


def test_the_error_code_exists_and_counts_as_a_refusal() -> None:
    assert CODE in get_args(ErrorCode)
    assert CODE in REFUSALS
    assert ToolError(code=CODE, message="m").code == CODE


def test_a_call_beyond_the_cap_answers_reply_call_cap(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    traces: list[ToolTrace] = []
    model = fake(ai(tool_calls=reads(5)))
    run(engine, item_id, model, Tools(), traces, Limits(max_steps_item=1, max_calls_reply=2))
    results = turns(engine, item_id)[0].tool_results
    assert [r["result"]["ok"] for r in results] == [True, True, False, False, False]
    for refused in results[2:]:
        assert refused["result"]["data"] is None
        assert refused["result"]["error"]["code"] == CODE
        assert "2 tool calls" in refused["result"]["error"]["message"]


def test_each_refused_call_is_a_tool_trace(engine: Engine) -> None:
    run_id, (item_id,) = start(engine)
    traces: list[ToolTrace] = []
    run(engine, item_id, fake(ai(tool_calls=reads(5))), Tools(), traces,
        Limits(max_steps_item=1, max_calls_reply=2))  # fmt: skip
    assert len(traces) == 5
    assert [t.ok for t in traces[:2]] == [True, True]
    for trace in traces[2:]:
        assert (trace.tool, trace.ctx, trace.ok, trace.error_code, trace.refused) == (
            "extract_text", "item", False, CODE, True,
        )  # fmt: skip
        assert (trace.run_id, trace.item_id, trace.step) == (run_id, item_id, 1)
        assert trace.cached is False and trace.latency_ms >= 0


# --- guards: what decision 158 keeps -------------------------------------------------------


def test_a_refused_call_still_never_runs_and_saves_nothing(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    tools = Tools()
    traces: list[ToolTrace] = []
    outcome = run(engine, item_id, fake(ai(tool_calls=[*reads(2), SAVE])), tools, traces,
                  Limits(max_steps_item=1, max_calls_reply=2))  # fmt: skip
    assert tools.saved == []
    assert outcome.state is ItemState.FAILED
    assert [t.error_code for t in traces if t.tool == "save_draft"] == [CODE]


def test_the_refusals_still_count_towards_the_tool_retries(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    traces: list[ToolTrace] = []
    model = fake(ai(tool_calls=reads(200)))
    outcome = run(engine, item_id, model, Tools(), traces,
                  Limits(max_steps_item=5, max_calls_reply=4))  # fmt: skip
    assert outcome.state is ItemState.FAILED
    assert outcome.reason == "tool_retries: extract_text"
    assert len(model.seen) == 1
    assert sum(t.ok for t in traces) == 4
