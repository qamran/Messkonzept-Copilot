"""MKC-54 (rulings M3 and M4): the per-session call limit, its setting, and `mkc mcp serve`.

Assumed interface (the development agent may rename it with a reason in the PR body):

- `mkc.mcp_server.limits.CallLimit(max_calls)`: `spend()` counts one call and raises
  `CallLimitExceeded` from call `max_calls + 1` on; one `CallLimit` per MCP session.
- The setting `mcp_max_calls_per_session` (env `MKC_MCP_MAX_CALLS_PER_SESSION`), a
  positive integer; `.env.example` carries it (the existing `.env.example` test checks
  that the file as it is gives the defaults).
- The CLI sub-app `mcp` with one command, `serve` (stdio only, M3).
"""

from typing import Any

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from mkc.config import Settings
from tests.helpers.cli import strip_ansi


def limits() -> Any:
    from mkc.mcp_server import limits as module

    return module


def test_the_limit_allows_max_calls_and_refuses_the_next() -> None:
    module = limits()
    limit = module.CallLimit(3)
    for _ in range(3):
        limit.spend()
    with pytest.raises(module.CallLimitExceeded):
        limit.spend()
    with pytest.raises(module.CallLimitExceeded):
        limit.spend()  # stays refused


def test_each_limit_counts_on_its_own() -> None:
    module = limits()
    first, second = module.CallLimit(1), module.CallLimit(1)
    first.spend()
    second.spend()  # a new session starts with a fresh count
    with pytest.raises(module.CallLimitExceeded):
        first.spend()


def test_the_call_limit_setting_has_a_positive_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_MCP_MAX_CALLS_PER_SESSION", raising=False)
    default = Settings().mcp_max_calls_per_session
    assert isinstance(default, int) and default > 0


def test_the_call_limit_setting_is_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MKC_MCP_MAX_CALLS_PER_SESSION", "7")
    assert Settings().mcp_max_calls_per_session == 7


@pytest.mark.parametrize("value", [0, -1])
def test_the_call_limit_setting_must_be_positive(value: int) -> None:
    assert Settings(mcp_max_calls_per_session=1).mcp_max_calls_per_session == 1
    with pytest.raises(ValidationError):
        Settings(mcp_max_calls_per_session=value)


def test_the_cli_has_an_mcp_serve_command() -> None:
    from mkc.cli import app

    result = CliRunner().invoke(app, ["mcp", "--help"])

    assert result.exit_code == 0, result.output
    assert "serve" in strip_ansi(result.output)


def test_serve_offers_no_transport_but_stdio() -> None:
    """M3: stdio only; no HTTP transport and no host or port option."""
    from mkc.cli import app

    result = CliRunner().invoke(app, ["mcp", "serve", "--help"])

    assert result.exit_code == 0, result.output
    help_text = strip_ansi(result.output).lower()
    for option in ("--transport", "--host", "--port"):
        assert option not in help_text
