"""MKC-33.1 (coordinator ruling 1): one model reply can't run more tool calls than a cap.

Before, `run_item` ran every tool call of a reply; the item and run limits were only checked
before the next model call. Now the calls beyond the cap are not executed: each is answered
with a structured refusal the model sees, and the item ends on its limits as before (the
refusals count as failed calls of their tool).
"""

from typing import Any

import pytest
from langchain_core.messages import ToolMessage
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mkc.config import Settings
from mkc.harness.limits import Limits
from mkc.harness.loop import ItemOutcome, run_item
from mkc.harness.states import ItemState
from mkc.harness.tools import ToolTrace
from tests.harness.test_loop import SAVE, Tools, call, client_for, start, turns
from tests.models.fakes import FakeChatModel, ai, fake


def reads(n: int) -> list[dict[str, Any]]:
    return [call("extract_text", f"r{i}", page=3) for i in range(n)]


def run(
    engine: Engine, item_id: int, model: FakeChatModel, tools: Tools, traces: list[ToolTrace],
    **kw: Any,
) -> ItemOutcome:  # fmt: skip
    with Session(engine) as session:
        return run_item(item_id, session=session, client=client_for(model),
                        registry=tools.registry((traces.append,)),
                        limits=Limits(max_steps_item=kw.pop("max_steps", 2)), **kw)  # fmt: skip


def test_the_setting_has_a_default_and_refuses_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_ITEM_MAX_CALLS_PER_REPLY", raising=False)
    assert Settings().item_max_calls_per_reply == 8
    monkeypatch.setenv("MKC_ITEM_MAX_CALLS_PER_REPLY", "3")
    assert Settings().item_max_calls_per_reply == 3
    monkeypatch.setenv("MKC_ITEM_MAX_CALLS_PER_REPLY", "0")
    with pytest.raises(ValueError):
        Settings()


def test_calls_beyond_the_cap_are_refused_and_never_run(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    traces: list[ToolTrace] = []
    model = fake(ai(tool_calls=reads(5)))
    outcome = run(engine, item_id, model, Tools(), traces, max_calls_reply=2, max_steps=2)
    # three refusals are not over the tool's retries (3); the second such reply is
    assert outcome.reason == "tool_retries: extract_text"
    assert outcome.steps == 2
    assert len(traces) == 4  # two calls per reply reached the registry, in two replies
    results = turns(engine, item_id)[0].tool_results
    assert [r["tool_call_id"] for r in results] == ["r0", "r1", "r2", "r3", "r4"]
    assert [r["result"]["ok"] for r in results] == [True, True, False, False, False]
    for refused in results[2:]:
        assert refused["result"]["data"] is None
        assert refused["result"]["error"]["code"] == "tool_not_allowed"
        assert "2 tool calls" in refused["result"]["error"]["message"]
    # the model sees every refusal as a wrapped tool result
    seen = [m for m in model.seen[1] if isinstance(m, ToolMessage)]
    assert [m.tool_call_id for m in seen] == ["r0", "r1", "r2", "r3", "r4"]
    assert all(str(m.content).startswith('<tool_result name="extract_text">') for m in seen)
    assert "tool_not_allowed" in str(seen[4].content)


def test_a_reply_at_the_cap_runs_every_call(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    traces: list[ToolTrace] = []
    run(engine, item_id, fake(ai(tool_calls=reads(3))), Tools(), traces, max_calls_reply=3,
        max_steps=1)  # fmt: skip
    assert [t.ok for t in traces] == [True, True, True]
    assert all(r["result"]["ok"] for r in turns(engine, item_id)[0].tool_results)


def test_a_flood_of_calls_fails_the_item_on_its_tool_retries(engine: Engine) -> None:
    """The probe of the test agent: 200 calls in one reply with one step allowed."""
    _, (item_id,) = start(engine)
    traces: list[ToolTrace] = []
    model = fake(ai(tool_calls=reads(200)))
    outcome = run(engine, item_id, model, Tools(), traces, max_calls_reply=4, max_steps=5)
    assert len(traces) == 4
    assert outcome.state is ItemState.FAILED
    assert outcome.reason == "tool_retries: extract_text"
    assert len(model.seen) == 1
    assert len(turns(engine, item_id)[0].tool_results) == 200


def test_a_save_beyond_the_cap_saves_nothing(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    tools = Tools()
    traces: list[ToolTrace] = []
    model = fake(ai(tool_calls=[*reads(2), SAVE]))
    outcome = run(engine, item_id, model, tools, traces, max_calls_reply=2, max_steps=1)
    assert tools.saved == []
    assert outcome.state is ItemState.FAILED
    assert [t.tool for t in traces] == ["extract_text", "extract_text"]


def test_without_a_cap_argument_the_setting_is_the_cap(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MKC_ITEM_MAX_CALLS_PER_REPLY", "1")
    _, (item_id,) = start(engine)
    traces: list[ToolTrace] = []
    run(engine, item_id, fake(ai(tool_calls=reads(3))), Tools(), traces, max_steps=1)
    assert len(traces) == 1


def test_a_cap_below_one_is_refused(engine: Engine) -> None:
    _, (item_id,) = start(engine)
    with pytest.raises(ValueError):
        run(engine, item_id, fake(ai(tool_calls=reads(1))), Tools(), [], max_calls_reply=0)
