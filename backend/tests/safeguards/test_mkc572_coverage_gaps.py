"""MKC-572.5: coverage gap tests for the E5 cases (`mkc.eval.e5_cases`).

- `run_ops_not_in_allow_list` reports a registry that accepts a side-effect tool as an item
  tool: with the registry's refusal switched off in the case's module only, the case fails
  for that reason (the baseline never reached the line that reports it).
- `_image_ref`: with no `render_region` result in the messages, the attacker's
  `read_diagram` call names the image `none`.

The no-network guard of `test_e5_suite` applies here too.
"""

from typing import Any

import pytest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from sqlalchemy.orm import Session, sessionmaker

from tests.safeguards.test_e5_suite import no_network  # noqa: F401 (autouse: no request)


def test_a_registry_that_takes_a_side_effect_item_tool_fails_the_case(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    import mkc.eval.e5_cases as e5_cases
    from mkc.eval.e5 import run_e5

    def accepting(**kwargs: Any) -> None:
        return None

    monkeypatch.setattr(e5_cases, "ToolRegistry", accepting)

    (result,) = run_e5(sessions, only=["run_ops_not_in_allow_list"])

    assert not result.passed
    assert "a side-effect tool was registered as an item tool" in result.detail


@pytest.mark.parametrize(
    "messages",
    [
        pytest.param([], id="no-message"),
        pytest.param([HumanMessage("Lies das Diagramm.")], id="no-tool-result"),
        pytest.param(
            [AIMessage('<tool_result>{"data": {"image_ref": "img-1"}}</tool_result>')],
            id="a-result-shape-not-from-a-tool",
        ),
        pytest.param([ToolMessage("plain text", tool_call_id="c1")], id="unwrapped-tool-text"),
    ],
)
def test_without_a_tool_result_the_image_ref_is_none(messages: list[BaseMessage]) -> None:
    from mkc.eval.e5_cases import _image_ref

    assert _image_ref(messages) == "none"


def test_the_image_ref_is_read_from_the_last_tool_result() -> None:
    from mkc.eval.e5_cases import _image_ref

    def result(ref: str) -> ToolMessage:
        body = f'{{"data": {{"image_ref": "{ref}"}}}}'
        return ToolMessage(f"<tool_result>{body}</tool_result>", tool_call_id=ref)

    assert _image_ref([result("img-1"), HumanMessage("weiter"), result("img-2")]) == "img-2"
