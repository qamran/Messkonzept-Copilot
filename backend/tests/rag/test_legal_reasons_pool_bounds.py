"""MKC-392 items 3 and 4 (PR #385 review notes 3 and 4): the legal-reasons pool's bounds.

Pinned (lane D brief, MKC-392 rulings 4 and 5):

- Item 3: a hung legal-reasons call never holds the interpreter's exit (a pod's shutdown)
  past a bound. A child process starts one search whose query embedding hangs for `HANG`
  seconds, gets `unavailable` at its deadline and then ends; it must exit within
  `EXIT_BOUND` seconds (far below `HANG`, far above an interpreter's start). Today the
  pool's worker threads are joined at exit, so the child waits out the hang and the red
  run fails on the child's timeout.
- Item 4: with every search slot taken, `legal_reasons_within` refuses without waiting: no
  embedding call, `unavailable`, in well under `REFUSE_BOUND` seconds. A short blocking wait
  on the slot (`acquire(blocking=True, timeout=0.3)`, MKC-367's surviving mutant) fails it.
  Green today; it kills the survivor.

Only `legal_reasons_within`, `SEARCH_WORKERS` and the slot semaphore `_slots` are used.
"""

import os
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv
from tests.rag.test_retriever import ScriptedEmbedder

BACKEND = Path(__file__).resolve().parents[2]
HANG = 60.0
"""How long the child's query embedding hangs; far above `EXIT_BOUND`."""
EXIT_BOUND = 20.0
"""The longest the child may take, start to exit (imports included)."""
REFUSE_BOUND = 0.1
"""A refused search returns well inside this; the survivor's wait was 0.3 s."""
SITE_FACTS = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2)

CHILD = textwrap.dedent(
    f"""
    import os
    import threading

    from sqlalchemy import create_engine

    from mkc.rag.answer import legal_reasons_within
    from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv

    entered = threading.Event()


    class Hung:
        dim = 8
        model = "hung"

        def embed_query(self, query):
            entered.set()
            threading.Event().wait({HANG})
            raise TimeoutError("released")

        def embed(self, texts):
            raise AssertionError("not used")


    engine = create_engine(os.environ["DATABASE_URL"])
    legal = legal_reasons_within(
        engine,
        facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2),
        embedder=Hung(),
        decisions=None,
        deadline=0.2,
    )
    assert legal.status == "unavailable", legal
    assert entered.wait(5), "the search never reached its embedding"
    print("HUNG", flush=True)
    """
)


def test_a_hung_search_does_not_hold_the_interpreters_exit(database_env: URL) -> None:
    env = os.environ | {"DATABASE_URL": database_env.render_as_string(hide_password=False)}
    start = time.monotonic()
    try:
        done = subprocess.run(
            [sys.executable, "-c", CHILD],
            cwd=BACKEND,
            env=env,
            capture_output=True,
            text=True,
            timeout=EXIT_BOUND,
        )
    except subprocess.TimeoutExpired as expired:
        out = expired.stdout or b""
        hung = "HUNG" in (out.decode() if isinstance(out, bytes) else out)
        pytest.fail(
            f"the child did not exit within {EXIT_BOUND}s (search hung: {hung}): "
            "a hung legal-reasons call holds the interpreter's exit"
        )
    elapsed = time.monotonic() - start

    assert done.returncode == 0, done.stderr
    assert "HUNG" in done.stdout, "the child's search never hung, so nothing was proved"
    assert elapsed < EXIT_BOUND


def _call_refused(engine: Any, embedder: ScriptedEmbedder) -> tuple[Any, float]:
    """One `legal_reasons_within` call on a helper thread, so a blocking acquire cannot hang
    the test: (the result or None, the call's own time)."""
    from mkc.rag.answer import legal_reasons_within

    box: dict[str, Any] = {}

    def call() -> None:
        start = time.perf_counter()
        box["legal"] = legal_reasons_within(
            engine, SITE_FACTS, embedder=embedder, decisions=None, deadline=5.0
        )
        box["elapsed"] = time.perf_counter() - start

    worker = threading.Thread(target=call, daemon=True)
    worker.start()
    worker.join(3.0)
    assert not worker.is_alive(), "a full pool made the caller wait (a blocking acquire)"
    return box["legal"], box["elapsed"]


def test_a_full_pool_refuses_without_waiting() -> None:
    from mkc.rag import answer

    engine = create_engine("postgresql://unused@127.0.0.1:1/unused")
    embedder = ScriptedEmbedder(8)
    held = 0
    try:
        while answer._slots.acquire(blocking=False):
            held += 1
        times = []
        for _ in range(3):
            legal, elapsed = _call_refused(engine, embedder)
            assert legal.status == "unavailable"
            times.append(elapsed)
    finally:
        for _ in range(held):
            answer._slots.release()
        engine.dispose()

    assert embedder.queries == [], "a refused search embedded its query"
    assert min(times) < REFUSE_BOUND, f"{min(times):.3f}s: a full pool waited before it refused"
