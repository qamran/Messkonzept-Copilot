"""MKC-485 item 4 (coordinator ruling 5): the examples cache counts its expiry from before
`compute` (MKC-438 mutation survivor 2).

`ExamplesCache.get` reads the clock, then computes outside the lock (decision 183), then keeps
the value until `<time read before compute> + seconds`. A slow computation therefore never
stretches how long a value is kept. A mutant that reads the clock again after `compute` lived
through MKC-438's tests; this test kills it.

Pinned interface: `ExamplesCache(seconds, clock)` and `get(compute)`, as built in MKC-438.
"""

from typing import Any

from mkc.api.public import ExamplesCache

SECONDS = 300.0
SLOW = 200.0


def test_expiry_counts_from_before_a_slow_compute() -> None:
    now = [1000.0]
    cache = ExamplesCache(SECONDS, clock=lambda: now[0])

    def slow() -> list[dict[str, Any]]:
        now[0] += SLOW  # the computation itself takes 200 s on the clock
        return [{"id": "first"}]

    assert cache.get(slow) == [{"id": "first"}]

    now[0] = 1000.0 + SECONDS - 1
    assert cache.get(lambda: [{"id": "second"}]) == [{"id": "first"}]

    now[0] = 1000.0 + SECONDS  # 300 s after the clock was read, 100 s after compute ended
    assert cache.get(lambda: [{"id": "second"}]) == [{"id": "second"}]
