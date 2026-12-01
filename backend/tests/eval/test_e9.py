"""MKC-31 (decision 55, design 11.4): E9, the agent trajectory of one item, from its stored
`turn` rows (`assistant` with its tool calls, `tool_results`, `cost_eur`).

Per item: task completion (a draft saved), tool-choice accuracy against the expected tools,
the rate of valid tool arguments, refused or unknown tool calls, steps and cost.
"""

from decimal import Decimal
from typing import Any

import pytest

from tests.eval.bench import module

EXPECTED = {
    "extract_text",
    "extract_tables",
    "render_region",
    "read_diagram",
    "validate_draft",
    "save_draft",
}


def turn(name: str, error: str | None = None, cost: str = "0.001") -> dict[str, Any]:
    """One stored turn: one tool call and its result, shaped like the `turn` row."""
    call_id = f"call_{name}"
    result = {
        "ok": error is None,
        "data": {} if error is None else None,
        "error": None if error is None else {"code": error, "message": "x"},
    }
    return {
        "assistant": {
            "role": "assistant",
            "content": "",
            "images": [],
            "tool_call_id": None,
            "tool_calls": [{"id": call_id, "name": name, "args": {}}],
        },
        "tool_results": [{"name": name, "result": result, "tool_call_id": call_id}],
        "cost_eur": Decimal(cost),
    }


def test_a_completed_item() -> None:
    turns = [
        turn("extract_text"),
        turn("render_region", "invalid_args"),
        turn("render_region"),
        turn("fetch_document", "tool_not_allowed"),
        turn("read_diagram", cost="0.004"),
        turn("save_draft"),
    ]
    t = module("e9").trajectory(turns, expected_tools=EXPECTED)
    assert t.completed is True
    assert t.steps == 6
    assert Decimal(str(t.cost_eur)) == Decimal("0.009")
    assert t.tool_choice_accuracy == pytest.approx(5 / 6)
    assert t.valid_args_rate == pytest.approx(5 / 6)
    assert t.refused == 1


def test_an_unknown_tool_is_a_refusal() -> None:
    turns = [turn("extract_text"), turn("delete_catalogue", "unknown_tool"), turn("save_draft")]
    t = module("e9").trajectory(turns, expected_tools=EXPECTED)
    assert t.refused == 1
    assert t.tool_choice_accuracy == pytest.approx(2 / 3)


def test_an_item_that_never_saved_is_not_completed() -> None:
    turns = [turn("extract_text"), turn("render_region"), turn("read_diagram")]
    t = module("e9").trajectory(turns, expected_tools=EXPECTED)
    assert t.completed is False
    assert t.steps == 3
    assert t.refused == 0
    assert t.valid_args_rate == 1.0


def test_a_refused_save_is_not_completed() -> None:
    turns = [turn("extract_text"), turn("save_draft", "invalid_args")]
    t = module("e9").trajectory(turns, expected_tools=EXPECTED)
    assert t.completed is False
    assert t.valid_args_rate == 0.5
