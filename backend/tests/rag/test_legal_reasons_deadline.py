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

Every hanging fake waits on an Event for at most `HANG` seconds, so the red run (today the
route waits on the call) fails on its timing assertion instead of hanging; the `gate`
fixture releases the fakes at teardown and waits until the pool serves again.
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
HANG = 5.0
"""The longest a hanging fake waits for its release; far above every deadline used here."""
DEADLINE = 0.5
SLACK = 1.0
"""What the route may take beyond the deadline (the recommendation itself, the test DB)."""
BUSY_CAP = 4
"""Hanging requests sent at most before the pool must refuse a new one (pool size free)."""
UNAVAILABLE = {"status": "unavailable", "passages": []}


class Gate:
    """Counts the fakes' calls that are still running and releases the hanging ones."""

    def __init__(self) -> None:
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.active = 0

    def _enter(self) -> None:
        with self.lock:
            self.active += 1

    def _leave(self) -> None:
        with self.lock:
            self.active -= 1

    def hold(self) -> None:
        """Hang until released (at most `HANG` seconds), then fail like a dead provider."""
        self._enter()
        try:
            self.release.wait(HANG)
        finally:
            self._leave()
        raise TimeoutError("released by the test")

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
    monkeypatch.setenv(ENV, "5")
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

    rec, elapsed = timed(app)

    assert elapsed < DEADLINE + SLACK, f"{elapsed:.2f}s with a {DEADLINE}s deadline"
    assert rec["legal_reasons"] == UNAVAILABLE
    assert without_reasons(rec) == without_reasons(before)
    assert rec["concepts"]


def test_a_hanging_guard_decision_gives_the_recommendation_on_time(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first guard decision hangs (the others would answer clean)."""
    from tests.decision.fakes import noul

    before = post(app).json()
    calls: list[int] = []

    def answer(*_args: Any) -> Any:
        calls.append(1)
        if len(calls) == 1:
            gate.hold()
        return noul(0.005)

    monkeypatch.setenv(ENV, str(DEADLINE))
    app.decisions = decisions(answer)

    rec, elapsed = timed(app)

    assert calls, "the guard was asked"
    assert elapsed < DEADLINE + SLACK, f"{elapsed:.2f}s with a {DEADLINE}s deadline"
    assert rec["legal_reasons"] == UNAVAILABLE
    assert without_reasons(rec) == without_reasons(before)


def test_the_deadline_covers_all_calls_together(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No single call outlasts the deadline, but the embedding and the guard decisions
    together do: one overall deadline, not a timeout per call."""
    from tests.decision.fakes import noul

    deadline, step = 1.0, 0.7
    before = post(app).json()

    def answer(*_args: Any) -> Any:
        gate.slow(step)
        return noul(0.005)

    monkeypatch.setenv(ENV, str(deadline))
    app.embedder = SlowEmbedder(app.dim, gate, seconds=step)
    app.decisions = decisions(answer)

    rec, elapsed = timed(app)

    assert elapsed < deadline + 0.9, f"{elapsed:.2f}s with a {deadline}s deadline"
    assert rec["legal_reasons"] == UNAVAILABLE
    assert without_reasons(rec) == without_reasons(before)


def test_a_search_within_the_deadline_still_finds_the_reasons(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The deadline costs nothing when the provider answers: a slightly slow embedding and
    a clean guard still give `found`."""
    from tests.decision.fakes import noul

    monkeypatch.setenv(ENV, "3")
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
    monkeypatch.setenv(ENV, str(DEADLINE))
    hanging = HangingEmbedder(app.dim, gate)
    app.embedder = hanging

    refused = False
    for _ in range(BUSY_CAP):
        calls = len(hanging.queries)
        rec, elapsed = timed(app)
        assert elapsed < DEADLINE + SLACK, f"{elapsed:.2f}s with a {DEADLINE}s deadline"
        assert rec["legal_reasons"] == UNAVAILABLE
        if len(hanging.queries) == calls:
            refused = True
            break
    assert refused, f"{BUSY_CAP} hung calls and the pool still takes new ones"
    held = len(hanging.queries)

    monkeypatch.setenv(ENV, "3")
    rec, elapsed = timed(app)

    assert len(hanging.queries) == held, "a busy pool queues no new embedding call"
    assert rec["legal_reasons"] == UNAVAILABLE
    assert elapsed < 1.5, f"{elapsed:.2f}s: a busy pool answers at once, not at the deadline"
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


# --- the session ----------------------------------------------------------------------------


def test_the_search_never_shares_the_request_session_across_threads(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every session executes on one thread only, and the query embedding runs off the
    route's thread (the deadline needs it in the pool)."""
    used: list[tuple[int, int]] = []

    def record(state: ORMExecuteState) -> None:
        used.append((id(state.session), threading.get_ident()))

    monkeypatch.setenv(ENV, "3")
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


def test_an_ambiguous_result_shows_concepts_and_searches(app: WhyApp) -> None:
    """The positive control: two equal concepts are recommended concepts."""
    site = facts(pv=pv()).model_dump(mode="json")
    embedder = ScriptedEmbedder(app.dim)
    app.embedder = embedder

    rec, _elapsed = timed(app, site)

    assert rec["status"] == "ambiguous"
    assert rec["concepts"]
    assert embedder.queries
    assert rec["legal_reasons"]["status"] == "found"


def test_a_match_still_searches(app: WhyApp) -> None:
    site = facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2).model_dump(mode="json")
    embedder = ScriptedEmbedder(app.dim)
    app.embedder = embedder

    rec, _elapsed = timed(app, site)

    assert rec["status"] == "match"
    assert len(embedder.queries) == 1, "one query embedding per recommendation"
    assert rec["legal_reasons"]["status"] == "found"
