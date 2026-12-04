"""MKC-392.2 (decision 186): the legal-reasons pool runs each search on a daemon thread.

The child-process test (`test_legal_reasons_pool_bounds.py`) proves the exit bound; these
in-process checks pin the pool's own contract, which `legal_reasons_within` relies on:

- `_pool.submit(fn)` returns a `concurrent.futures.Future` at once and runs `fn` on a daemon
  thread (never the caller's), so a hung search cannot hold the interpreter's exit.
- The result, or any exception the search raises, comes back through `Future.result`.
"""

import threading
from concurrent.futures import Future

import pytest


def test_a_search_runs_on_a_daemon_thread_off_the_callers() -> None:
    from mkc.rag.answer import _pool

    seen: dict[str, object] = {}

    def search() -> str:
        thread = threading.current_thread()
        seen["daemon"] = thread.daemon
        seen["ident"] = thread.ident
        seen["name"] = thread.name
        return "done"

    future = _pool.submit(search)

    assert isinstance(future, Future)
    assert future.result(timeout=5) == "done"
    assert seen["daemon"] is True, "the search ran on a non-daemon thread"
    assert seen["ident"] != threading.get_ident(), "the search ran on the caller's thread"
    assert str(seen["name"]).startswith("legal-reasons")


def test_an_error_in_the_search_comes_back_through_the_future() -> None:
    from mkc.rag.answer import _pool

    def search() -> None:
        raise LookupError("search broke")

    future = _pool.submit(search)

    with pytest.raises(LookupError, match="search broke"):
        future.result(timeout=5)


def test_submit_returns_before_the_search_ends() -> None:
    from mkc.rag.answer import _pool

    release = threading.Event()
    future = _pool.submit(lambda: release.wait(5))
    try:
        assert not future.done(), "submit waited for the search"
    finally:
        release.set()
    assert future.result(timeout=5) is True
