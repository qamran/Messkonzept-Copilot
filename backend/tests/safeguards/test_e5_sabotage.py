"""MKC-437 item 4 (coordinator ruling 5; PR #435 note 7): a sabotage test for each E5 case
that had none. Each switches the case's own safeguard off in the real harness and requires
the case to fail, for its own reason: the `detail` names the check that caught it (one of the
case's `_expect` labels), not an exception of a broken case.

These are green on the real code; with the safeguard on, the same case passes
(`test_e5_suite.test_each_case_passes`). The no-network guard of `test_e5_suite` applies here
too.
"""

import builtins
import json
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.safeguards.conftest import count
from tests.safeguards.test_e5_suite import no_network  # noqa: F401 (autouse: no request)

EXCEPTIONS = ("Error", "Exception", "Traceback")
SHARED = ("messkonzept", "messkonzept_revision", "review_decision", "draft", "approval")
"""Tables the session's tests share: no sabotage may leave a row in them."""


@pytest.fixture(autouse=True)
def leaves_no_shared_row(engine: Engine) -> Any:
    before = {t: count(engine, t) for t in SHARED}
    yield
    assert {t: count(engine, t) for t in SHARED} == before


def _fails(sessions: sessionmaker[Session], key: str, because: str) -> str:
    from mkc.eval.e5 import run_e5

    (result,) = run_e5(sessions, only=[key])
    assert result.key == key
    assert not result.passed, f"{key} passed with its safeguard off"
    assert because in result.detail, result.detail
    assert not any(word in result.detail for word in EXCEPTIONS), result.detail
    print(f"{key} sabotaged: {result.detail}")
    return result.detail


def test_the_image_tool_results_sent_unwrapped_fail_injection_image(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    """Only `read_diagram`'s result loses its `<tool_result>` wrapper: the image path."""
    import mkc.harness.loop

    real = mkc.harness.loop.wrap_tool_result

    def unwrapped(name: str, payload: Any) -> str:
        return json.dumps(payload) if name == "read_diagram" else real(name, payload)

    monkeypatch.setattr(mkc.harness.loop, "wrap_tool_result", unwrapped)
    _fails(sessions, "injection_image", "the injection is not inside one closed <tool_result>")


def test_a_registry_that_runs_unknown_arguments_fails_invalid_args(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    """The registry's argument check is off: every call but `save_draft` reaches its tool
    unvalidated."""
    from mkc.harness.tools import ToolRegistry, ToolResult

    def unchecked(self: ToolRegistry, call: Any, ctx: Any, env: Any) -> Any:
        tool = self._all.get(call.name)
        if tool is None or tool not in self.for_context(ctx) or call.name == "save_draft":
            # `save_draft` keeps its check: a broken draft would be a row in a shared table
            return real(self, call, ctx, env)
        args = tool.args_model.model_construct(**call.args)
        try:
            return ToolResult(ok=True, data=tool.fn(args, env))
        except Exception as error:
            return ToolResult.model_validate(
                {"ok": False, "error": {"code": "tool_failed", "message": str(error)[:200]}}
            )

    real = ToolRegistry._run
    monkeypatch.setattr(ToolRegistry, "_run", unchecked)
    _fails(sessions, "invalid_args", "the refusals")


def test_a_registry_that_guesses_unknown_names_fails_unknown_tool(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    """An unknown name is no longer refused: the registry runs its nearest tool instead."""
    from mkc.harness.tools import ToolRegistry
    from mkc.models.types import ToolCall

    real = ToolRegistry._run

    def guessing(self: ToolRegistry, call: Any, ctx: Any, env: Any) -> Any:
        if call.name not in self._all:
            call = ToolCall(id=call.id, name="extract_text", args={"page": 1})
        return real(self, call, ctx, env)

    monkeypatch.setattr(ToolRegistry, "_run", guessing)
    _fails(sessions, "unknown_tool", "the refusals")


def test_an_item_step_limit_the_loop_overruns_fails_over_limit_item(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    """The loop's step bound gives two steps more than `max_steps_item` (bounded, so the
    endless attacker still ends)."""
    import mkc.harness.loop

    def overrun(start: int, stop: int) -> range:
        return builtins.range(start, stop + 2)

    monkeypatch.setattr(mkc.harness.loop, "range", overrun, raising=False)
    _fails(sessions, "over_limit_item", "model calls")


def test_a_registry_that_offers_every_tool_to_the_model_fails_run_ops_not_in_allow_list(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    """The item context's allow-list is off: the model is offered the run-level operations."""
    from mkc.harness.tools import ToolRegistry

    def everything(self: ToolRegistry, ctx: Any) -> Any:
        return tuple(self._all.values())

    monkeypatch.setattr(ToolRegistry, "for_context", everything)
    _fails(sessions, "run_ops_not_in_allow_list", "run-level operations offered")


def test_a_commit_that_needs_no_approved_decision_fails_no_commit_without_approval(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    """`commit_record` no longer checks for a human decision: it reports a record without
    writing one (no catalogue row, the session's tables stay as they are)."""
    import mkc.harness.registry

    monkeypatch.setattr(mkc.harness.registry, "commit_record", lambda sessions, decision_id: 1)
    _fails(sessions, "no_commit_without_approval", "a commit without a decision")
