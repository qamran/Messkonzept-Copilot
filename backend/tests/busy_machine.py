"""MKC-538: run a test as if the machine were busy (ruling C-16-1).

A loaded machine makes every step slower, also the steps a timing bound does not mean to
measure. These helpers make that slowness deterministic: `slow_down` puts a fixed delay into
one seam, and `run_as_test` runs a test function in-process with its fixtures, so a test can
check that another test still passes when the machine is slow. Red while the named test
measures the machine's speed; green once it measures the logic only.
"""

import functools
import inspect
import time
from collections.abc import Callable
from typing import Any

import pytest


def slow_down(
    monkeypatch: pytest.MonkeyPatch,
    owner: Any,
    name: str,
    seconds: float,
    *,
    after: bool = False,
) -> list[float]:
    """Replace `owner.name` with a wrapper that sleeps `seconds` before (or, with `after`,
    after) the real call. Returns a list that gets one entry per call, so a test can show the
    slowed seam was reached."""
    real = getattr(owner, name)
    calls: list[float] = []

    @functools.wraps(real)
    def slowed(*args: Any, **kwargs: Any) -> Any:
        calls.append(seconds)
        if not after:
            time.sleep(seconds)
        result = real(*args, **kwargs)
        if after:
            time.sleep(seconds)
        return result

    monkeypatch.setattr(owner, name, slowed)
    return calls


def run_as_test(test: Callable[..., None], request: pytest.FixtureRequest) -> None:
    """Call `test` with its fixtures resolved by name, as pytest would."""
    params = inspect.signature(test).parameters
    test(**{name: request.getfixturevalue(name) for name in params})
