"""MKC-485 item 2 (coordinator ruling 3): the limiter cleans its table at most once per window.

MKC-438 (decision 182) dropped the windows that are over on every new window, a first-time
client included, so a flood of one-off addresses rebuilt the whole table under the lock on
every request (20000 addresses: 12.11 s). Rule pinned here: at most one cleanup per window.

Pinned interface (the development agent builds it):

- `RateLimiter._sweep(self, now: float) -> None`: drops every window that is over at `now`.
  `allow` calls it under the lock, and only when no cleanup ran in the last `window` seconds
  (`now - <time of the last cleanup> >= window`; the first cleanup may run on the first call
  or only after one window). The tests count the cleanups by overriding `_sweep` in a
  subclass, never by wall-clock.

The last test needs no seam: it counts the requests after which the table did not grow by
one (each such request rebuilt or shrank the table).
"""

from itertools import pairwise

from mkc.api.public import WINDOW_SECONDS, RateLimiter


class CountingLimiter(RateLimiter):
    """Counts the cleanups through the pinned seam `_sweep(now)`."""

    def __init__(self, limit: int, now: list[float]) -> None:
        super().__init__(limit, clock=lambda: now[0])
        self.sweeps: list[float] = []

    def _sweep(self, now: float) -> None:
        self.sweeps.append(now)
        super()._sweep(now)  # the pinned seam; red until it exists


def test_a_flood_of_one_off_addresses_cleans_once() -> None:
    now = [0.0]
    limiter = CountingLimiter(5, now)
    limiter.allow("earlier")  # its window is over when the flood comes
    now[0] = WINDOW_SECONDS
    limiter.sweeps.clear()

    for n in range(5000):  # one instant, every request from a new address
        assert limiter.allow(f"one-off-{n}") is True

    assert len(limiter.sweeps) == 1, "one cleanup for the whole flood, not one per address"
    assert "earlier" not in limiter._windows
    assert len(limiter._windows) == 5000


def test_a_flood_over_ten_minutes_cleans_once_per_window() -> None:
    now = [0.0]
    limiter = CountingLimiter(5, now)
    largest = 0
    for tick in range(6001):  # ten new addresses per second for ten minutes, to 600.0 s
        now[0] = tick / 10
        assert limiter.allow(f"visitor-{tick}") is True
        largest = max(largest, len(limiter._windows))

    windows = int(600 / WINDOW_SECONDS)
    assert windows <= len(limiter.sweeps) <= windows + 1
    assert all(b - a >= WINDOW_SECONDS for a, b in pairwise(limiter.sweeps))
    # Cleaning once per window still bounds the table: at most two windows of addresses.
    assert largest <= 2 * 10 * WINDOW_SECONDS + 1


def test_a_cleanup_drops_the_windows_that_are_over() -> None:
    now = [0.0]
    limiter = CountingLimiter(5, now)
    for n in range(100):
        limiter.allow(f"one-off-{n}")
    now[0] = 2 * WINDOW_SECONDS  # a cleanup is due

    limiter.allow("newcomer")

    assert limiter.sweeps, "a cleanup runs once a window has passed"
    assert set(limiter._windows) == {"newcomer"}


def test_the_table_is_not_rebuilt_per_request() -> None:
    """Seam-free: within one window the table only grows, by one address per request."""
    now = [0.0]
    limiter = RateLimiter(5, clock=lambda: now[0])
    rebuilt = 0
    for second in range(600):  # one new address per second for ten minutes
        now[0] = float(second)
        before = len(limiter._windows)
        limiter.allow(f"visitor-{second}")
        if len(limiter._windows) != before + 1:
            rebuilt += 1

    assert rebuilt <= int(600 / WINDOW_SECONDS) + 1


def test_a_known_client_gets_a_new_window_without_a_cleanup() -> None:
    """Guard: a client whose own window is over is allowed again, whether or not a cleanup
    is due, and a refused client stays refused until its window is over."""
    now = [0.0]
    limiter = RateLimiter(2, clock=lambda: now[0])
    assert [limiter.allow("busy") for _ in range(3)] == [True, True, False]

    now[0] = WINDOW_SECONDS - 1
    assert limiter.allow("busy") is False

    now[0] = WINDOW_SECONDS
    assert limiter.allow("busy") is True
    assert limiter.allow("busy") is True
    assert limiter.allow("busy") is False
