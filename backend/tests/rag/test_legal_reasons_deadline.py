"""MKC-367: legal reasons never hold up a recommendation (PR #358 review notes 1 and 2).

Pinned (lane D brief, wave 10; decision 135):

- `Settings.legal_reasons_deadline_seconds` (`MKC_LEGAL_REASONS_DEADLINE_SECONDS`, a float
  above 0, default a few seconds) is one overall deadline for the legal reasons: the query
  embedding and every guard decision together. The recommend route reads it per request
  (`get_settings()`, the environment), so a test sets it with `monkeypatch.setenv`.
- On expiry the recommendation comes back at once with
  `legal_reasons == {"status": "unavailable", "passages": []}`, the rest unchanged.
- The search runs in a small bounded pool. A call that outlives the deadline keeps its slot
  until it returns; when every slot is busy the next request answers `unavailable` at once,
  without queueing and without a new embedding call. A freed slot serves again.
- The search never uses the request's SQLAlchemy session from another thread (it opens its
  own); the query embedding does not run on the route's thread.
- Only with a recommended concept (`concepts` not empty): for "no match", a conditional
  result or an out-of-scope site there is no embedding and no guard decision, and
  `legal_reasons` is `null` (the UI already shows no "Legal reasons" region for null).

Every hanging fake waits on an Event for at most `HANG` seconds, so a route that waits on
the call fails its "no hanging call had ended" assertion instead of hanging; the `gate`
fixture releases the fakes at teardown and waits until the pool serves again.

MKC-538 (decision 273): no test here bounds the request's wall time, which a busy machine
stretches (the recommendation, the test DB, the worker's start). Each checks facts that hold
whatever the machine's speed: the route answered while a hanging call still hung (the
`Gate` counts the holds that ended), the pool's answer to each request (the `Slots` spy), the
calls the fakes saw. A test that expects `found` runs under `FOUND_DEADLINE` (ruling C-16-8).
The route's deadline itself is checked only in `test_legal_reasons_deadline_gaps.py`.
"""

import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.engine import URL
from sqlalchemy.orm import ORMExecuteState, Session

from tests.advisor.scenarios import HEAT_PUMP_2, OPERATOR, facts, pv
from tests.advisor.test_rules_api import user
from tests.rag.test_legal_reasons_api import SITE
from tests.rag.test_retriever import ScriptedEmbedder
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app

ENV = "MKC_LEGAL_REASONS_DEADLINE_SECONDS"
HANG = 60.0
"""The longest a hanging fake waits for its release. Only a cap (the `gate` fixture releases
the fakes at once): a route that waited on a hung call would answer only after it. MKC-538
(ruling C-16-6) raised it from 5 s: on a busy machine the busy-pool test's requests together
outlast 5 s, and a capped fake then ended and freed its slot mid-test (one loaded request
took 4.89 s, so four take about 20 s; 60 s keeps a wide margin and costs a passing run
nothing)."""
DEADLINE = 0.5
FOUND_DEADLINE = 2 * HANG
"""MKC-538 (ruling C-16-8): the deadline of a test that expects `found`. Nothing hangs there,
so the deadline is setup, not a bound the test measures; a busy machine's slow search must not
outlast it (a 6.5 s slower search outlasted the 3 s and the default 6 s ones)."""
BUSY_CAP = 4
"""Hanging requests sent at most before the pool must refuse a new one (pool size free)."""
UNAVAILABLE = {"status": "unavailable", "passages": []}


class Gate:
    """Counts the fakes' calls that are still running and releases the hanging ones."""

    def __init__(self) -> None:
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.active = 0
        self.held = 0
        """Holds started."""
        self.ended = 0
        """Holds that ended (released or at the `HANG` cap)."""

    def _enter(self) -> None:
        with self.lock:
            self.active += 1

    def _leave(self) -> None:
        with self.lock:
            self.active -= 1

    def hold(self) -> None:
        """Hang until released (at most `HANG` seconds), then fail like a dead provider."""
        self._enter()
        with self.lock:
            self.held += 1
        try:
            self.release.wait(HANG)
        finally:
            with self.lock:
                self.ended += 1
            self._leave()
        raise TimeoutError("released by the test")

    def wait_held(self, count: int, timeout: float = HANG) -> bool:
        """Wait (bounded) until `count` holds have started; a search keeps running after the
        route answered, so a slow worker reaches its fake late but does reach it."""
        end = time.monotonic() + timeout
        while self.held < count and time.monotonic() < end:
            time.sleep(0.02)
        return self.held >= count

    def slow(self, seconds: float) -> None:
        self._enter()
        try:
            time.sleep(seconds)
        finally:
            self._leave()

    def drain(self, timeout: float = 2 * HANG) -> None:
        self.release.set()
        end = time.monotonic() + timeout
        while self.active and time.monotonic() < end:
            time.sleep(0.02)


class Slots:
    """MKC-538: wraps the pool's semaphore (`mkc.rag.answer._slots`) and records the answer
    to each non-blocking acquire: True a search was accepted, False the pool refused it."""

    def __init__(self, real: Any) -> None:
        self.real = real
        self.answers: list[bool] = []

    def acquire(self, blocking: bool = True, timeout: float | None = None) -> bool:
        got: bool = self.real.acquire(blocking, timeout)
        if not blocking:
            self.answers.append(got)
        return got

    def release(self) -> None:
        self.real.release()


class StillClock:
    """MKC-572.1 (PR #575 note 1; the `LateClock` approach of the gaps file): the answer
    module's `time`, its `monotonic` standing still. The worker's own deadline check then
    never passes, however late a busy machine starts it, so it always reaches its first guard
    decision; the route still waits the real deadline (its wait is `until - monotonic()`,
    the whole deadline, in real seconds)."""

    def __init__(self) -> None:
        self.now = time.monotonic()

    def monotonic(self) -> float:
        return self.now


def spy_on_slots(monkeypatch: pytest.MonkeyPatch) -> Slots:
    import mkc.rag.answer

    slots = Slots(mkc.rag.answer._slots)
    monkeypatch.setattr(mkc.rag.answer, "_slots", slots)
    return slots


class HangingEmbedder(ScriptedEmbedder):
    """Every query embedding hangs until the gate releases it, then raises."""

    def __init__(self, dim: int, gate: Gate) -> None:
        super().__init__(dim)
        self.gate = gate

    def embed_query(self, query: str) -> list[float]:
        self.queries.append(query)
        self.gate.hold()
        raise AssertionError("unreachable")


class SlowEmbedder(ScriptedEmbedder):
    """Embeds to `e0` after `seconds`; records the thread it ran on."""

    def __init__(self, dim: int, gate: Gate, seconds: float = 0.0) -> None:
        super().__init__(dim)
        self.gate = gate
        self.seconds = seconds
        self.threads: list[int] = []

    def embed_query(self, query: str) -> list[float]:
        self.threads.append(threading.get_ident())
        self.gate.slow(self.seconds)
        return super().embed_query(query)


def decisions(answer: Any) -> Any:
    from mkc.decision.client import DecisionClient
    from tests.decision.fakes import ScriptedDecisionModel

    return DecisionClient(ScriptedDecisionModel(answer=answer))


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


@pytest.fixture
def gate(app: WhyApp, monkeypatch: pytest.MonkeyPatch) -> Iterator[Gate]:
    """Torn down before `app`: release every fake, then wait (bounded) until a plain search
    is served again, so no hung worker reaches the next test."""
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


def post(app: WhyApp, site: dict[str, Any] = SITE) -> Any:
    return app.client.post(RECOMMEND, json=site, headers=user())


def timed(app: WhyApp, site: dict[str, Any] = SITE) -> tuple[dict[str, Any], float]:
    start = time.monotonic()
    response = post(app, site)
    elapsed = time.monotonic() - start
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body, elapsed


def without_reasons(rec: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in rec.items() if k != "legal_reasons"}


# --- the deadline -------------------------------------------------------------------------


def test_a_hanging_query_embedding_gives_the_recommendation_on_time(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = post(app).json()
    monkeypatch.setenv(ENV, str(DEADLINE))
    app.embedder = HangingEmbedder(app.dim, gate)

    rec, _elapsed = timed(app)

    assert gate.ended == 0, "the route answered only after the hanging embedding ended"
    assert rec["legal_reasons"] == UNAVAILABLE
    assert without_reasons(rec) == without_reasons(before)
    assert rec["concepts"]
    assert gate.wait_held(1), "the query embedding was asked"


def test_a_hanging_guard_decision_gives_the_recommendation_on_time(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first guard decision hangs (the others would answer clean). MKC-572.1: the
    answer module's clock stands still (`StillClock`), so the worker asks the guard however
    late it starts, and the route's real wait is `DEADLINE`."""
    import mkc.rag.answer
    from tests.decision.fakes import noul

    before = post(app).json()
    monkeypatch.setattr(mkc.rag.answer, "time", StillClock())
    calls: list[int] = []

    def answer(*_args: Any) -> Any:
        calls.append(1)
        if len(calls) == 1:
            gate.hold()
        return noul(0.005)

    monkeypatch.setenv(ENV, str(DEADLINE))
    app.decisions = decisions(answer)

    rec, _elapsed = timed(app)

    assert gate.ended == 0, "the route answered only after the hanging guard decision ended"
    assert rec["legal_reasons"] == UNAVAILABLE
    assert gate.wait_held(1), "the guard was asked"
    assert without_reasons(rec) == without_reasons(before)


def test_the_deadline_covers_all_calls_together(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No single call outlasts the deadline, but the embedding and the guard decisions
    together do: one overall deadline, not a timeout per call. A busy machine only makes
    each call longer, so the search never fits the deadline and stops asking."""
    from tests.decision.fakes import noul

    deadline, step = 1.0, 0.7
    monkeypatch.setenv(ENV, str(2 * HANG))  # nothing hangs: a full search on any machine
    before = post(app).json()
    full = len(before["legal_reasons"]["passages"])
    asked: list[int] = []

    def answer(*_args: Any) -> Any:
        asked.append(1)
        gate.slow(step)
        return noul(0.005)

    monkeypatch.setenv(ENV, str(deadline))
    app.embedder = SlowEmbedder(app.dim, gate, seconds=step)
    app.decisions = decisions(answer)

    rec, _elapsed = timed(app)

    assert rec["legal_reasons"] == UNAVAILABLE
    assert without_reasons(rec) == without_reasons(before)
    gate.drain()
    assert full > 1, "a full search asks more than one guard decision"
    assert len(asked) < full, f"{len(asked)} of {full} guard decisions: the search ran on"


def test_a_search_within_the_deadline_still_finds_the_reasons(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The deadline costs nothing when the provider answers: a slightly slow embedding and
    a clean guard still give `found`."""
    from tests.decision.fakes import noul

    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    app.embedder = SlowEmbedder(app.dim, gate, seconds=0.2)
    app.decisions = decisions(lambda *_a: noul(0.005))

    rec, _elapsed = timed(app)

    assert rec["legal_reasons"]["status"] == "found"
    assert {p["guard"] for p in rec["legal_reasons"]["passages"]} == {"clean"}


# --- the bounded pool ---------------------------------------------------------------------


def test_a_busy_pool_answers_unavailable_at_once_and_recovers(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hung calls do not pile up: once every slot holds a hung call, a new request makes no
    embedding call and answers at once, even with a long deadline; released slots serve
    again."""
    slots = spy_on_slots(monkeypatch)
    monkeypatch.setenv(ENV, str(DEADLINE))
    hanging = HangingEmbedder(app.dim, gate)
    app.embedder = hanging

    refused, accepted = False, 0
    for _ in range(BUSY_CAP):
        asked = len(slots.answers)
        rec, _elapsed = timed(app)
        assert len(slots.answers) == asked + 1, "the route asked the pool once, without waiting"
        assert rec["legal_reasons"] == UNAVAILABLE
        if not slots.answers[-1]:
            refused = True
            break
        accepted += 1
        assert gate.wait_held(accepted), "an accepted search reached its embedding"
    assert refused, f"{BUSY_CAP} hung calls and the pool still takes new ones"
    held = len(hanging.queries)
    assert held == accepted

    # A deadline far above `HANG`: a route that waited for a slot or for the deadline would
    # answer only after a hanging call ended.
    monkeypatch.setenv(ENV, str(2 * HANG))
    rec, _elapsed = timed(app)

    assert slots.answers[-1] is False, "the busy pool refused the request"
    assert gate.ended == 0, "a busy pool answers at once, not after a hanging call ended"
    assert len(hanging.queries) == held, "a busy pool queues no new embedding call"
    assert rec["legal_reasons"] == UNAVAILABLE
    assert rec["concepts"]

    gate.drain()
    app.embedder = ScriptedEmbedder(app.dim)
    end = time.monotonic() + 2 * HANG
    status = None
    while time.monotonic() < end:
        status = post(app).json()["legal_reasons"]["status"]
        if status == "found":
            break
        time.sleep(0.1)
    assert status == "found", "the released slots serve again"


BUSY_RECOMMENDATION = 1.6
"""MKC-538: how much longer the recommendation itself (rules, catalogue, test DB) takes on a
busy machine; above `SLACK` and above the "at once" bound, as on CI (PR #534's first run:
`1.69s with a 0.5s deadline`)."""


def test_the_busy_pool_test_holds_on_a_busy_machine(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-538 (ruling C-16-1): the busy-pool test measures the deadline and the pool, not
    the machine. A busy machine slows the recommendation, which runs outside the legal
    reasons' deadline; the test must still pass. Red while it bounds the whole request's
    wall time (`2.1xs with a 0.5s deadline`)."""
    import mkc.advisor.api
    from tests.busy_machine import run_as_test, slow_down

    with monkeypatch.context() as busy:
        slowed = slow_down(busy, mkc.advisor.api, "recommend_site", BUSY_RECOMMENDATION)
        run_as_test(test_a_busy_pool_answers_unavailable_at_once_and_recovers, request)
    assert slowed, "the busy machine slowed the recommendation"


@pytest.mark.parametrize(
    "test",
    [
        test_a_hanging_query_embedding_gives_the_recommendation_on_time,
        test_a_hanging_guard_decision_gives_the_recommendation_on_time,
        test_the_deadline_covers_all_calls_together,
    ],
    ids=lambda test: test.__name__.removeprefix("test_"),
)
def test_the_deadline_tests_hold_on_a_busy_machine(
    test: Any, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-538 (ruling C-16-4): the other deadline tests measure the deadline, not the
    machine, on the same busy machine as the busy-pool test. Red while they bound the whole
    request's wall time."""
    import mkc.advisor.api
    from tests.busy_machine import run_as_test, slow_down

    with monkeypatch.context() as busy:
        slowed = slow_down(busy, mkc.advisor.api, "recommend_site", BUSY_RECOMMENDATION)
        run_as_test(test, request)
    assert slowed, "the busy machine slowed the recommendation"


SLOW_WORKER_START = 2.5
"""MKC-572.1 (PR #575 note 1): how much later a busy machine's worker starts its search (the
session, the concepts, the retrieval), above the hanging guard test's old 2 s deadline
(`GUARD_DEADLINE`, removed)."""


def test_the_hanging_guard_test_holds_on_a_slow_worker_start(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-572.1: the hanging guard test checks that the deadline covers a guard decision,
    not how fast the worker reaches it. Red while the worker's own deadline check can pass
    before the first guard decision (then no guard is ever asked)."""
    import mkc.rag.answer
    from tests.busy_machine import run_as_test, slow_down

    with monkeypatch.context() as busy:
        slowed = slow_down(busy, mkc.rag.answer, "find_legal_reasons", SLOW_WORKER_START)
        run_as_test(test_a_hanging_guard_decision_gives_the_recommendation_on_time, request)
    assert slowed, "the busy machine slowed the worker's start"


# --- the session ----------------------------------------------------------------------------


def test_the_search_never_shares_the_request_session_across_threads(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every session executes on one thread only, and the query embedding runs off the
    route's thread (the deadline needs it in the pool)."""
    used: list[tuple[int, int]] = []

    def record(state: ORMExecuteState) -> None:
        used.append((id(state.session), threading.get_ident()))

    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    embedder = SlowEmbedder(app.dim, gate)
    app.embedder = embedder
    event.listen(Session, "do_orm_execute", record)
    try:
        rec, _elapsed = timed(app)
    finally:
        event.remove(Session, "do_orm_execute", record)

    assert rec["legal_reasons"]["status"] == "found"
    assert used, "the route read the catalogue"
    threads: dict[int, set[int]] = {}
    for session, thread in used:
        threads.setdefault(session, set()).add(thread)
    shared = {s: t for s, t in threads.items() if len(t) > 1}
    assert not shared, f"a session was used from several threads: {shared}"
    route_thread = used[0][1]
    assert embedder.threads
    assert route_thread not in embedder.threads, "the embedding ran on the route's thread"


# --- only with a recommended concept --------------------------------------------------------

NO_CONCEPT = {
    "no-match": facts(sve=[{"type": "heat_pump", "modul14a": 1}]),
    "conditional": facts(pv=pv(generation_metered=None)),
    "out-of-scope": facts(
        out_of_scope=[{"reason": "commercial", "message": "Die Anlage ist gewerblich."}]
    ),
}


@pytest.mark.parametrize("name", list(NO_CONCEPT))
def test_no_search_without_a_recommended_concept(app: WhyApp, name: str) -> None:
    site = NO_CONCEPT[name].model_dump(mode="json")
    asked: list[Any] = []

    def answer(*args: Any) -> Any:
        asked.append(args)
        raise AssertionError("no guard decision without a recommended concept")

    embedder = ScriptedEmbedder(app.dim)
    app.embedder = embedder
    app.decisions = decisions(answer)

    rec, _elapsed = timed(app, site)

    assert rec["concepts"] == [], f"{name}: the scenario recommends no concept"
    assert rec["operator_id"] == OPERATOR
    assert embedder.queries == [], "no query embedding"
    assert asked == [], "no guard decision"
    assert rec["legal_reasons"] is None


def test_an_ambiguous_result_shows_concepts_and_searches(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The positive control: two equal concepts are recommended concepts."""
    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    site = facts(pv=pv()).model_dump(mode="json")
    embedder = ScriptedEmbedder(app.dim)
    app.embedder = embedder

    rec, _elapsed = timed(app, site)

    assert rec["status"] == "ambiguous"
    assert rec["concepts"]
    assert embedder.queries
    assert rec["legal_reasons"]["status"] == "found"


def test_a_match_still_searches(app: WhyApp, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV, str(FOUND_DEADLINE))
    site = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2).model_dump(mode="json")
    embedder = ScriptedEmbedder(app.dim)
    app.embedder = embedder

    rec, _elapsed = timed(app, site)

    assert rec["status"] == "match"
    assert len(embedder.queries) == 1, "one query embedding per recommendation"
    assert rec["legal_reasons"]["status"] == "found"


BUSY_SEARCH = 6.5
"""MKC-538 (ruling C-16-8): how much longer the search itself (the worker's session, the
concepts, the retrieval) may take on a busy machine; above the 3 s deadlines and the default
6 s deadline under which the tests that expect `found` ran (the red run slowed the search by
this much for real). Nothing hangs in those tests."""


def record_deadlines(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """MKC-538 (ruling C-16-11): records the deadline each legal reasons search is given,
    through the route (`mkc.advisor.api`) or a direct call (`mkc.rag.answer`). No wait: a
    test that expects `found` finishes as soon as the answer is there."""
    import mkc.advisor.api
    import mkc.rag.answer

    real = mkc.rag.answer.legal_reasons_within
    deadlines: list[float] = []

    def recorded(*args: Any, deadline: float, **kwargs: Any) -> Any:
        deadlines.append(deadline)
        return real(*args, deadline=deadline, **kwargs)

    monkeypatch.setattr(mkc.rag.answer, "legal_reasons_within", recorded)
    monkeypatch.setattr(mkc.advisor.api, "legal_reasons_within", recorded)
    return deadlines


@pytest.mark.parametrize(
    "test",
    [
        test_a_search_within_the_deadline_still_finds_the_reasons,
        test_the_search_never_shares_the_request_session_across_threads,
        test_an_ambiguous_result_shows_concepts_and_searches,
        test_a_match_still_searches,
    ],
    ids=lambda test: test.__name__.removeprefix("test_"),
)
def test_the_found_tests_hold_on_a_busy_machine(
    test: Any, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MKC-538 (rulings C-16-8 and C-16-11): a test that expects `found` checks the search,
    not the machine's speed: every search it makes has a deadline above `BUSY_SEARCH`, what a
    busy machine's search may take. Red while its deadline is one a slow search outlasts. The
    test runs at full speed; it only records the deadlines (`record_deadlines`)."""
    from tests.busy_machine import run_as_test

    with monkeypatch.context() as busy:
        deadlines = record_deadlines(busy)
        run_as_test(test, request)
    assert deadlines, "the test searched"
    assert min(deadlines) > BUSY_SEARCH, f"deadlines {deadlines}: a busy machine outlasts them"
