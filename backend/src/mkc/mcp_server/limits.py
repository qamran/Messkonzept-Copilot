"""The per-session call limit of the MCP server (MKC-54, ruling M4).

It stands for a rate limit: one stdio process serves one MCP session, and that session may
make at most `MKC_MCP_MAX_CALLS_PER_SESSION` tool calls. Every call counts, a refused one
too (ruling M11), so a flood of bad calls is limited as well. A new session starts fresh.
"""


class CallLimitExceeded(Exception):
    """The session has used up its tool calls."""


class CallLimit:
    """Counts one session's tool calls; `spend` refuses every call past `max_calls`."""

    def __init__(self, max_calls: int) -> None:
        if max_calls < 1:
            raise ValueError("max_calls must be at least 1")
        self.max_calls = max_calls
        self.calls = 0

    def spend(self) -> None:
        """Count one call; raise `CallLimitExceeded` from call `max_calls + 1` on."""
        self.calls += 1
        if self.calls > self.max_calls:
            raise CallLimitExceeded(
                f"call limit reached: this session may make {self.max_calls} tool calls;"
                " start a new session"
            )
