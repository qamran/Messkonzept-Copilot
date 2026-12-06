"""MKC-438 item 2 (coordinator ruling 3): the rate limiter's table stays bounded.

Pinned rule (one rule, the test agent's choice under ruling 3): a client that arrives for the
first time also drops every window that is over. So one-off addresses never hold more than
one window's worth of entries. Read through `RateLimiter._windows` (the client table), as
`test_public_limiter_units.py` already does.
"""

from mkc.api.public import WINDOW_SECONDS, RateLimiter


def clocked(limit: int = 5) -> tuple[RateLimiter, list[float]]:
    now = [0.0]
    return RateLimiter(limit, clock=lambda: now[0]), now


def test_a_new_address_drops_the_windows_that_are_over() -> None:
    limiter, now = clocked()
    for n in range(100):
        limiter.allow(f"one-off-{n}")
    now[0] += WINDOW_SECONDS

    limiter.allow("newcomer")  # a first-time client, no known client returns

    assert set(limiter._windows) == {"newcomer"}


def test_one_off_addresses_never_hold_more_than_two_windows() -> None:
    """MKC-485 (ruling 3) cleans at most once per window, so the table may hold the windows
    of up to two windows' worth of addresses (MKC-438 pinned one)."""
    limiter, now = clocked()
    largest = 0
    for second in range(600):  # one new address per second for ten minutes
        now[0] = float(second)
        assert limiter.allow(f"visitor-{second}") is True
        largest = max(largest, len(limiter._windows))

    assert largest <= 2 * WINDOW_SECONDS + 1


def test_a_cleanup_keeps_a_refused_client_refused() -> None:
    """Guard: dropping the windows that are over never drops one that is still running."""
    limiter, now = clocked(limit=2)
    assert [limiter.allow("busy") for _ in range(3)] == [True, True, False]

    for second in range(1, 59):
        now[0] = float(second)
        assert limiter.allow(f"visitor-{second}") is True
        assert limiter.allow("busy") is False

    now[0] = WINDOW_SECONDS
    assert limiter.allow("busy") is True
