"""MKC-438 item 5 (coordinator ruling 6): `ExamplesCache` computes outside its lock.

Pinned rule (one rule, the test agent's choice under ruling 6): no single-flight. A caller
that finds no valid examples computes them itself, without holding the lock while it does,
so a slow database never makes the other requests wait for it. The lock guards only the
kept value. Today the second caller waits on the lock until the first has computed.
"""

import threading
from typing import Any

from mkc.api.public import ExamplesCache

TIMEOUT = 2.0


def run(cache: ExamplesCache, compute: Any, results: dict[str, Any], name: str) -> None:
    try:
        results[name] = cache.get(compute)
    except Exception as error:  # a red run reports, never hangs
        results[name] = error


def test_two_cold_requests_compute_at_the_same_time() -> None:
    cache = ExamplesCache(300, clock=lambda: 0.0)
    both_inside = threading.Barrier(2, timeout=TIMEOUT)
    results: dict[str, Any] = {}

    def compute(name: str) -> Any:
        def inner() -> list[dict[str, Any]]:
            both_inside.wait()  # passes only when the other caller computes too
            return [{"id": name}]

        return inner

    threads = [
        threading.Thread(target=run, args=(cache, compute(name), results, name))
        for name in ("first", "second")
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(TIMEOUT * 3)

    assert not any(thread.is_alive() for thread in threads)
    assert results == {"first": [{"id": "first"}], "second": [{"id": "second"}]}


def test_a_valid_kept_value_is_served_without_computing() -> None:
    """Guard: moving the computation out of the lock still keeps and serves the value."""
    cache = ExamplesCache(300, clock=lambda: 0.0)
    assert cache.get(lambda: [{"id": "kept"}]) == [{"id": "kept"}]

    assert cache.get(lambda: [{"id": "never"}]) == [{"id": "kept"}]
