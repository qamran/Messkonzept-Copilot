"""MKC-639: the item loop tells the model when its steps run out.

Production E6 Job C (10.12.2026): DeepSeek V4.1 Flash had every fact by step 2 and then
re-read the page until the step limit, never calling `save_draft`. When 1 to 3 steps are
left, the loop adds a note naming them; the last step offers only `save_draft`. A model that
saves early sees neither, so its requests (and replay keys) stay as they were.
"""

from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage

from mkc.harness.limits import Limits, StopEvent
from mkc.harness.loop import ItemOutcome
from mkc.harness.prompts import step_budget_note
from mkc.harness.states import ItemState
from tests.harness.test_item_limits import item_run
from tests.harness.test_loop import READ, SAVE, STEP_COST, start
from tests.models.fakes import FakeChatModel, ai, fake


def _notes(messages: list[BaseMessage]) -> list[str]:
    return [
        str(m.content)
        for m in messages
        if isinstance(m, HumanMessage)
        and "save_draft" in str(m.content)
        and "left" in str(m.content)
    ]


def _names(model: FakeChatModel) -> list[str]:
    return [t["function"]["name"] for t in model.bound_tools]


def test_the_note_names_the_steps_left() -> None:
    assert "3 steps left" in step_budget_note(3)
    assert "save_draft" in step_budget_note(3)
    assert "last step" in step_budget_note(1)
    assert "save_draft" in step_budget_note(1)


def test_the_last_three_steps_get_the_note(engine: Any) -> None:
    _, (item_id,) = start(engine)
    model = fake(ai(tool_calls=[READ]))
    events: list[StopEvent] = []
    outcome = item_run(engine, item_id, model, Limits(max_steps_item=5), events)
    assert outcome.reason == "step_limit"
    seen = model.seen
    assert len(seen) == 5
    assert _notes(seen[0]) == [] and _notes(seen[1]) == []
    # the note is the last message before steps 3, 4 and 5
    for call_index, left in ((2, 3), (3, 2), (4, 1)):
        last = seen[call_index][-1]
        assert isinstance(last, HumanMessage)
        assert last.content == step_budget_note(left)


def test_the_last_step_offers_only_save_draft(engine: Any) -> None:
    _, (item_id,) = start(engine)
    model = fake(ai(tool_calls=[READ]))
    item_run(engine, item_id, model, Limits(max_steps_item=5), [])
    names = _names(model)
    per_call, rest = divmod(len(names) - 1, 4)
    assert rest == 0 and per_call > 1
    assert names[-1:] == ["save_draft"]
    assert names[:per_call] == names[per_call : 2 * per_call]  # the earlier steps: every tool
    assert "extract_text" in names[:per_call]


def test_a_model_that_saves_early_sees_no_note(engine: Any) -> None:
    _, (item_id,) = start(engine)
    model = fake(ai(tool_calls=[READ]), ai(tool_calls=[SAVE]))
    outcome = item_run(engine, item_id, model, Limits(), [])
    assert outcome.state == ItemState.DRAFT_SAVED
    assert all(_notes(messages) == [] for messages in model.seen)
    assert "save_draft" in _names(model) and "extract_text" in _names(model)


def test_a_save_on_the_last_step_saves_the_draft(engine: Any) -> None:
    _, (item_id,) = start(engine)
    model = fake(ai(tool_calls=[READ]), ai(tool_calls=[READ]), ai(tool_calls=[SAVE]))
    outcome = item_run(engine, item_id, model, Limits(max_steps_item=3), [])
    assert outcome == ItemOutcome(item_id, ItemState.DRAFT_SAVED, None, 3, 3 * STEP_COST)


def test_a_short_step_limit_gets_no_note_and_every_tool(engine: Any) -> None:
    """With 3 steps or fewer there is no budget to manage (the E5 cases and tight tests run
    1 to 3 steps): every step offers every item tool, and no note is added."""
    _, (item_id,) = start(engine)
    model = fake(ai(tool_calls=[READ]))
    item_run(engine, item_id, model, Limits(max_steps_item=3), [])
    assert all(_notes(messages) == [] for messages in model.seen)
    names = _names(model)
    per_call, rest = divmod(len(names), 3)
    assert rest == 0 and names[-per_call:] == names[:per_call]
    assert "extract_text" in names[-per_call:]
