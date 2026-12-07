"""MKC-367 mutation pass (test agent): gaps the red tests left open.

Each test here failed against a mutant of the development agent's code and passes on it
(lane file, "Mutation pass (MKC-367)"):

- Decision 135 names the pool size (`SEARCH_WORKERS` = 2) and the default deadline (6 s).
- The pool never queues: every accepted search starts at once, and a search refused while
  the pool is full never runs later.
- A search that outlives its deadline asks no further guard decision (`until`), and none at
  all once the deadline has passed.
- The worker closes its own session, and never runs on the request's database connection.
- The wrapper never raises: a failed submit frees its slot, an error in the search is
  `unavailable`.
- "Ask why": an undecodable prompt file is 503; an unknown record is 404 before the prompt
  is read.

The hanging fakes are the bounded ones of `test_legal_reasons_deadline.py` (`HANG`).

MKC-538 (ruling C-16-8, decision 273): no test here bounds a request's wall time from above,
which a busy machine stretches. The route's deadline is checked by the timeout it gives the
search (`Waits`) and by a lower bound on its own wait, which load only lengthens; the full
pool's refusal by the `Slots` spy and the `Gate`; a test that expects `found` runs under
`FOUND_DEADLINE`.
"""

import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.scenarios import HEAT_PUMP_2, facts, pv
from tests.advisor.test_rules_api import user
from tests.rag.test_legal_reasons_deadline import (
    BUSY_RECOMMENDATION,
    BUSY_SEARCH,
    ENV,
    FOUND_DEADLINE,
    HANG,
    UNAVAILABLE,
    Gate,
    HangingEmbedder,
    decisions,
    post,
    record_deadlines,
    spy_on_slots,
    timed,
)
from tests.rag.test_retriever import ScriptedEmbedder
from tests.rag.why_fixtures import QUESTION, RECORD, WHY, WhyApp, build_app

SITE_FACTS = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2)
"""A match with three relevant passages (`tests.rag.test_legal_reasons_api.SITE`)."""


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


@pytest.fixture
def gate(app: WhyApp, monkeypatch: pytest.MonkeyPatch) -> Iterator[Gate]:
    """As in `test_legal_reasons_deadline.py`: release every fake, then wait (bounded) until
    a plain search is served again."""
    held = Gate()
    yield held
    held.drain()
    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    app.embedder = ScriptedEmbedder(app.dim)
    app.decisions = None
    end = time.monotonic() + 2 * HANG
    while time.monotonic() < end:
        response = post(app)
        if (
            response.status_code == 200
            and (response.json()["legal_reasons"] or {}).get("status") == "found"
        ):
            return
        time.sleep(0.1)


def wait_for(condition: Any, timeout: float = 2.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return bool(condition())


class CountingGuard:
    """Guard decisions that answer clean after `seconds`; counts the calls."""

    def __init__(self, seconds: float = 0.0) -> None:
        self.seconds = seconds
        self.calls = 0
        self.running = 0
        self.lock = threading.Lock()

    def __call__(self, *_args: Any) -> Any:
        from tests.decision.fakes import noul

        with self.lock:
            self.calls += 1
            self.running += 1
        try:
            time.sleep(self.seconds)
        finally:
            with self.lock:
                self.running -= 1
        return noul(0.005)


class Waits:
    """MKC-538: wraps the search pool (`mkc.rag.answer._pool`) and records the timeout the
    route gives each search's `result`: the deadline it waits, whatever the machine's speed."""

    def __init__(self, real: Any) -> None:
        self.real = real
        self.timeouts: list[float | None] = []

    def submit(self, fn: Any) -> Any:
        future = self.real.submit(fn)
        waits = self

        class Recorded:
            def result(self, timeout: float | None = None) -> Any:
                waits.timeouts.append(timeout)
                return future.result(timeout)

        return Recorded()


def spy_on_waits(monkeypatch: pytest.MonkeyPatch) -> Waits:
    import mkc.rag.answer

    waits = Waits(mkc.rag.answer._pool)
    monkeypatch.setattr(mkc.rag.answer, "_pool", waits)
    return waits


def time_legal_reasons(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """MKC-538: times the route's legal reasons step alone (`legal_reasons_within`), not the
    recommendation around it."""
    import mkc.advisor.api

    real = mkc.advisor.api.legal_reasons_within
    took: list[float] = []

    def timed_within(*args: Any, **kwargs: Any) -> Any:
        start = time.monotonic()
        try:
            return real(*args, **kwargs)
        finally:
            took.append(time.monotonic() - start)

    monkeypatch.setattr(mkc.advisor.api, "legal_reasons_within", timed_within)
    return took


# --- decision 135's numbers ---------------------------------------------------------------


def test_decision_135_pins_two_workers_and_six_seconds() -> None:
    from mkc.config import Settings
    from mkc.rag.answer import SEARCH_WORKERS

    assert SEARCH_WORKERS == 2
    assert Settings.model_fields["legal_reasons_deadline_seconds"].default == 6.0


# --- the route waits the deadline, not longer --------------------------------------------------


def test_the_route_waits_the_deadline_and_no_longer(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With a 1.5 s deadline and a hung embedding the route waits for the search with a
    timeout of at most the deadline, and answers while the embedding still hangs. MKC-538
    (ruling C-16-8): the upper bound is the timeout the route gives, not the request's wall
    time; the lower bound times the legal reasons step alone, and load only lengthens it."""
    deadline = 1.5
    monkeypatch.setenv(ENV, str(deadline))
    waits = spy_on_waits(monkeypatch)
    took = time_legal_reasons(monkeypatch)
    app.embedder = HangingEmbedder(app.dim, gate)

    rec, _elapsed = timed(app)

    assert rec["legal_reasons"] == UNAVAILABLE
    assert gate.ended == 0, "the route answered only after the hanging embedding ended"
    assert len(waits.timeouts) == 1, f"the route waited {len(waits.timeouts)} times"
    timeout = waits.timeouts[0]
    assert timeout is not None and timeout <= deadline, f"waits {timeout}, deadline {deadline}s"
    assert took and took[0] >= deadline - 0.1, f"{took}: the route waited the deadline"


# --- the pool never queues ------------------------------------------------------------------


def test_every_accepted_search_starts_and_a_refused_one_never_runs(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`SEARCH_WORKERS` hung requests each start their embedding; the next request is
    refused at once; after the release no search that was waiting runs (no queue). MKC-538
    (ruling C-16-8): "at once" is the pool's refusal (the `Slots` spy) while every hold still
    hangs, under a deadline far above `HANG`, not the request's wall time; a slow worker
    reaches its embedding late but does reach it (`Gate.wait_held`)."""
    from mkc.rag.answer import SEARCH_WORKERS

    slots = spy_on_slots(monkeypatch)
    monkeypatch.setenv(ENV, "0.5")
    hanging = HangingEmbedder(app.dim, gate)
    app.embedder = hanging

    for started in range(1, SEARCH_WORKERS + 1):
        rec, _elapsed = timed(app)
        assert rec["legal_reasons"] == UNAVAILABLE
        assert slots.answers[-1] is True, f"accepted search {started} was refused"
        assert gate.wait_held(started), f"accepted search {started} did not start"
        assert len(hanging.queries) == started

    # A route that waited for a slot or for the deadline would answer only after a hold ended.
    monkeypatch.setenv(ENV, str(2 * HANG))
    rec, _elapsed = timed(app)
    assert rec["legal_reasons"] == UNAVAILABLE
    assert slots.answers[-1] is False, "the full pool refused the request"
    assert gate.ended == 0, "a full pool answers at once, not after a hanging call ended"

    gate.drain()
    time.sleep(0.5)
    assert len(hanging.queries) == SEARCH_WORKERS, "a refused search ran later (a queue)"


@pytest.mark.parametrize(
    "test",
    [
        test_the_route_waits_the_deadline_and_no_longer,
        test_every_accepted_search_starts_and_a_refused_one_never_runs,
    ],
    ids=lambda test: test.__name__.removeprefix("test_"),
)
def test_the_wall_time_tests_hold_on_a_busy_machine(
    test: Any, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-538 (ruling C-16-8): the route's deadline and the full pool's refusal are checked
    on the busy machine of `test_legal_reasons_deadline.py` (the recommendation slowed by
    `BUSY_RECOMMENDATION`, outside the deadline). Red while they bound the whole request's
    wall time."""
    import mkc.advisor.api
    from tests.busy_machine import run_as_test, slow_down

    with monkeypatch.context() as busy:
        slowed = slow_down(busy, mkc.advisor.api, "recommend_site", BUSY_RECOMMENDATION)
        run_as_test(test, request)
    assert slowed, "the busy machine slowed the recommendation"


# --- the deadline inside the search -----------------------------------------------------------


def test_a_search_past_its_deadline_asks_no_guard_decision(app: WhyApp) -> None:
    from mkc.rag.answer import find_legal_reasons

    guard = CountingGuard()
    with Session(app.engine) as session:
        legal = find_legal_reasons(
            session,
            SITE_FACTS,
            embedder=ScriptedEmbedder(app.dim),
            decisions=decisions(guard),
            until=time.monotonic() - 1.0,
        )

    assert legal.status == "unavailable"
    assert guard.calls == 0, "no guard decision after the deadline"


class LateClock:
    """MKC-538 (ruling C-16-12): the answer module's `time`, its `monotonic` moved on by
    `offset`, so a test can let the deadline pass on the search's own clock."""

    def __init__(self) -> None:
        self.offset = 0.0

    def monotonic(self) -> float:
        return time.monotonic() + self.offset


class FreedSlots:
    """MKC-538: wraps the pool's semaphore (`mkc.rag.answer._slots`); `freed` is set once a
    search gave its slot back, that is, once the worker finished."""

    def __init__(self, real: Any) -> None:
        self.real = real
        self.freed = threading.Event()

    def acquire(self, blocking: bool = True, timeout: float | None = None) -> bool:
        got: bool = self.real.acquire(blocking, timeout)
        return got

    def release(self) -> None:
        self.real.release()
        self.freed.set()


def test_a_search_that_outlives_its_deadline_stops_asking(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first guard decision runs past the deadline; the second is never asked, although
    the search has more passages to screen: the worker checks the deadline itself before each
    guard decision (nobody cancels it). MKC-538 (ruling C-16-12): the deadline passes on the
    search's own clock (the first guard moves it past), not after a worker start of unknown
    length; the real deadline is `FOUND_DEADLINE`, so even a slow start reaches the first
    guard."""
    import mkc.rag.answer
    from mkc.rag.answer import legal_reasons_within
    from tests.decision.fakes import noul

    clock = LateClock()
    monkeypatch.setattr(mkc.rag.answer, "time", clock)
    slots = FreedSlots(mkc.rag.answer._slots)
    monkeypatch.setattr(mkc.rag.answer, "_slots", slots)
    calls: list[int] = []

    def answer(*_args: Any) -> Any:
        calls.append(1)
        clock.offset += 2 * FOUND_DEADLINE
        return noul(0.005)

    legal = legal_reasons_within(
        app.engine,
        SITE_FACTS,
        embedder=ScriptedEmbedder(app.dim),
        decisions=decisions(answer),
        deadline=FOUND_DEADLINE,
    )

    assert legal.status == "unavailable"
    assert slots.freed.wait(HANG), "the worker finished"
    assert len(calls) == 1, f"{len(calls)} guard decisions; the second came after the deadline"


BUSY_START = 0.3
"""MKC-538 (ruling C-16-12): how much later a busy machine's worker reaches its first guard
decision (the session, the concepts, the retrieval), inside the deadline."""


def test_the_outliving_search_test_holds_on_a_busy_machine(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-538 (ruling C-16-12): the test that a search past its deadline stops asking checks
    the deadline, not how fast the worker starts. Red while it counts the guard decisions that
    fit into the deadline after a start of unknown length."""
    import mkc.rag.answer
    from tests.busy_machine import run_as_test, slow_down

    with monkeypatch.context() as busy:
        slowed = slow_down(busy, mkc.rag.answer, "find_legal_reasons", BUSY_START)
        run_as_test(test_a_search_that_outlives_its_deadline_stops_asking, request)
    assert slowed, "the busy machine slowed the worker's start"


# --- the worker's own session -----------------------------------------------------------------


def test_the_worker_closes_its_own_session(app: WhyApp, monkeypatch: pytest.MonkeyPatch) -> None:
    import mkc.rag.answer as answer

    closed: list[int] = []
    opened: list[int] = []

    class Tracked(Session):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            opened.append(id(self))

        def close(self) -> None:
            closed.append(id(self))
            super().close()

    monkeypatch.setattr(answer, "Session", Tracked)
    legal = answer.legal_reasons_within(
        app.engine,
        SITE_FACTS,
        embedder=ScriptedEmbedder(app.dim),
        decisions=None,
        deadline=FOUND_DEADLINE,
    )

    assert legal.status == "found"
    assert opened, "the worker opened its own session"
    assert wait_for(lambda: set(opened) <= set(closed)), "the worker's session was not closed"


def test_the_worker_never_uses_the_request_connection(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No database connection runs statements on two threads during one recommendation."""
    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    used: dict[int, set[int]] = {}

    def record(conn: Any, *_args: Any) -> None:
        used.setdefault(id(conn.connection.dbapi_connection), set()).add(threading.get_ident())

    event.listen(Engine, "before_cursor_execute", record)
    try:
        rec, _elapsed = timed(app)
    finally:
        event.remove(Engine, "before_cursor_execute", record)

    assert rec["legal_reasons"]["status"] == "found"
    shared = {c: t for c, t in used.items() if len(t) > 1}
    assert not shared, f"a connection ran statements on several threads: {shared}"


# --- the wrapper never raises -------------------------------------------------------------------


def test_a_failed_submit_frees_its_slot(app: WhyApp, monkeypatch: pytest.MonkeyPatch) -> None:
    import mkc.rag.answer as answer

    class Refusing:
        def submit(self, *_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError("cannot schedule new futures after shutdown")

    real = answer._pool
    monkeypatch.setattr(answer, "_pool", Refusing())
    for _ in range(answer.SEARCH_WORKERS + 1):
        legal = answer.legal_reasons_within(
            app.engine,
            SITE_FACTS,
            embedder=ScriptedEmbedder(app.dim),
            decisions=None,
            deadline=FOUND_DEADLINE,
        )
        assert legal.status == "unavailable"
    monkeypatch.setattr(answer, "_pool", real)

    legal = answer.legal_reasons_within(
        app.engine,
        SITE_FACTS,
        embedder=ScriptedEmbedder(app.dim),
        decisions=None,
        deadline=FOUND_DEADLINE,
    )
    assert legal.status == "found", "every failed submit gave its slot back"


def test_an_error_in_the_search_is_unavailable(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    import mkc.rag.answer as answer

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("search broke")

    monkeypatch.setattr(answer, "find_legal_reasons", broken)
    legal = answer.legal_reasons_within(
        app.engine, SITE_FACTS, embedder=ScriptedEmbedder(app.dim), decisions=None, deadline=3
    )

    assert legal.status == "unavailable"


@pytest.mark.parametrize(
    "test",
    [
        test_the_worker_closes_its_own_session,
        test_the_worker_never_uses_the_request_connection,
        test_a_failed_submit_frees_its_slot,
    ],
    ids=lambda test: test.__name__.removeprefix("test_"),
)
def test_the_found_tests_hold_on_a_busy_machine(
    test: Any, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-538 (rulings C-16-8 and C-16-11): a test that expects `found` checks the search,
    not the machine's speed: every search it makes has a deadline above `BUSY_SEARCH`. Red
    while its deadline is one a slow search outlasts; the test runs at full speed."""
    from tests.busy_machine import run_as_test

    with monkeypatch.context() as busy:
        deadlines = record_deadlines(busy)
        run_as_test(test, request)
    assert deadlines, "the test searched"
    assert min(deadlines) > BUSY_SEARCH, f"deadlines {deadlines}: a busy machine outlasts them"


# --- "ask why" ------------------------------------------------------------------------------------


def ask(app: WhyApp, record_key: str = RECORD) -> Any:
    client = TestClient(app.app, raise_server_exceptions=False)
    return client.post(WHY, json={"record_key": record_key, "question": QUESTION}, headers=user())


def test_an_undecodable_prompt_file_is_503(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.api.why import UNAVAILABLE as WHY_UNAVAILABLE

    (tmp_path / "ask_why.v1.md").write_bytes(b"## System\n\n\xff\xfe broken\n")
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))
    app.answer_with("Die Wärmepumpe wird nach § 14a gesteuert.", [app.ids["§ 14a Abs. 1"]])

    response = ask(app)

    assert response.status_code == 503, response.text
    assert response.json() == {"detail": WHY_UNAVAILABLE}


def test_an_unknown_record_is_404_before_the_prompt_is_read(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))

    response = ask(app, record_key="unknown-operator:99")

    assert response.status_code == 404, response.text


# --- a conditional result ------------------------------------------------------------------------


def test_a_conditional_result_makes_no_search(app: WhyApp) -> None:
    """The red tests' "conditional" site has no open fact, so it gives `none`; a site whose
    generation meter is an open question gives `conditional` (MKC-315): no search either."""
    site = facts(pv=pv(generation_metered=None), unknown=["pv.generation_metered"])
    embedder = ScriptedEmbedder(app.dim)
    app.embedder = embedder

    rec, _elapsed = timed(app, site.model_dump(mode="json"))

    assert (rec["status"], rec["concepts"]) == ("conditional", [])
    assert embedder.queries == [], "no query embedding"
    assert rec["legal_reasons"] is None
