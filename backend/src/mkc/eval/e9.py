"""E9: the agent trajectory of one item from its stored `turn` rows (MKC-31.4, decision 55).

Each turn holds the assistant message with its tool calls, one result per call and the
turn's cost. Results stored as a blob ref must be resolved first
(`mkc.harness.checkpoint.stored_result`): the ref keeps `ok` but not the error code.

- `completed`: a `save_draft` call succeeded;
- `tool_choice_accuracy`: the calls to an expected tool / all calls;
- `valid_args_rate`: the calls not refused with `invalid_args` / all calls;
- `refused`: calls refused with a code of the harness's refusal set
  (`mkc.harness.tools.REFUSALS`: `unknown_tool`, `tool_not_allowed`, `reply_call_cap`);
  E9 imports that set, so a new refusal code is counted without a second edit (decision 201);
- `steps`: the turns; `cost_eur`: their summed cost.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from mkc.harness.tools import REFUSALS

__all__ = ["EXPECTED_TOOLS", "REFUSALS", "Trajectory", "trajectory"]

EXPECTED_TOOLS = frozenset(
    {"extract_text", "extract_tables", "render_region", "read_diagram", "validate_draft",
     "save_draft"}
)  # fmt: skip
"""The item tools of an extraction item (design 8.1)."""


@dataclass(frozen=True)
class Trajectory:
    completed: bool
    steps: int
    cost_eur: Decimal
    calls: int
    chosen_well: int  # calls to an expected tool
    valid_calls: int  # calls not refused with `invalid_args`
    tool_choice_accuracy: float | None
    valid_args_rate: float | None
    refused: int


def _error(result: Mapping[str, Any]) -> str | None:
    error = result.get("error")
    return str(error.get("code")) if isinstance(error, Mapping) else None


def trajectory(
    turns: Sequence[Mapping[str, Any]], *, expected_tools: Collection[str] = EXPECTED_TOOLS
) -> Trajectory:
    """The trajectory of one item's turns, in order."""
    names: list[str] = []
    errors: list[str | None] = []
    completed = False
    for turn in turns:
        for entry in turn.get("tool_results") or []:
            result = entry.get("result") or {}
            names.append(str(entry.get("name")))
            errors.append(_error(result))
            if entry.get("name") == "save_draft" and result.get("ok"):
                completed = True
    calls = len(names)
    chosen = sum(n in expected_tools for n in names)
    valid = sum(e != "invalid_args" for e in errors)
    return Trajectory(
        completed=completed,
        steps=len(turns),
        cost_eur=sum((Decimal(str(t.get("cost_eur") or 0)) for t in turns), Decimal(0)),
        calls=calls,
        chosen_well=chosen,
        valid_calls=valid,
        tool_choice_accuracy=chosen / calls if calls else None,
        valid_args_rate=valid / calls if calls else None,
        refused=sum(e in REFUSALS for e in errors),
    )
