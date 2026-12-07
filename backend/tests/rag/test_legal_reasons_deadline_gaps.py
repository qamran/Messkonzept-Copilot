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
    HANG,
    UNAVAILABLE,
    Gate,
    HangingEmbedder,
    decisions,
    post,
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
    """With a 1.5 s deadline and a hung embedding the route answers well before twice the
    deadline (the red tests' 0.5 s deadline and 1 s slack allow up to 3x)."""
    deadline = 1.5
    monkeypatch.setenv(ENV, str(deadline))
    app.embedder = HangingEmbedder(app.dim, gate)

    rec, elapsed = timed(app)

    assert rec["legal_reasons"] == UNAVAILABLE
    assert deadline - 0.1 <= elapsed < deadline + 0.9, f"{elapsed:.2f}s, deadline {deadline}s"


# --- the pool never queues ------------------------------------------------------------------


def test_every_accepted_search_starts_and_a_refused_one_never_runs(
    app: WhyApp, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`SEARCH_WORKERS` hung requests each start their embedding at once; the next request
    is refused at once; after the release no search that was waiting runs (no queue)."""
    from mkc.rag.answer import SEARCH_WORKERS

    monkeypatch.setenv(ENV, "0.5")
    hanging = HangingEmbedder(app.dim, gate)
    app.embedder = hanging

    for started in range(1, SEARCH_WORKERS + 1):
        rec, _elapsed = timed(app)
        assert rec["legal_reasons"] == UNAVAILABLE
        assert wait_for(lambda n=started: len(hanging.queries) == n), (
            f"accepted search {started} did not start: {len(hanging.queries)} embeddings"
        )

    monkeypatch.setenv(ENV, "3")
    rec, elapsed = timed(app)
    assert rec["legal_reasons"] == UNAVAILABLE
    assert elapsed < 1.5, f"{elapsed:.2f}s: a full pool answers at once"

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


def test_a_search_that_outlives_its_deadline_stops_asking(app: WhyApp) -> None:
    """Guard decisions of 0.4 s under a 0.6 s deadline: the first two start before it, the
    third would start after it and is never asked, even though nobody waits any more."""
    from mkc.rag.answer import legal_reasons_within

    guard = CountingGuard(seconds=0.4)
    legal = legal_reasons_within(
        app.engine,
        SITE_FACTS,
        embedder=ScriptedEmbedder(app.dim),
        decisions=decisions(guard),
        deadline=0.6,
    )
    assert legal.status == "unavailable"
    assert wait_for(lambda: guard.running == 0 and guard.calls >= 2, timeout=3.0)
    time.sleep(0.3)

    assert guard.calls == 2, f"{guard.calls} guard decisions; the third came after the deadline"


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
        deadline=3.0,
    )

    assert legal.status == "found"
    assert opened, "the worker opened its own session"
    assert wait_for(lambda: set(opened) <= set(closed)), "the worker's session was not closed"


def test_the_worker_never_uses_the_request_connection(app: WhyApp) -> None:
    """No database connection runs statements on two threads during one recommendation."""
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
            app.engine, SITE_FACTS, embedder=ScriptedEmbedder(app.dim), decisions=None, deadline=3
        )
        assert legal.status == "unavailable"
    monkeypatch.setattr(answer, "_pool", real)

    legal = answer.legal_reasons_within(
        app.engine, SITE_FACTS, embedder=ScriptedEmbedder(app.dim), decisions=None, deadline=3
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
    """MKC-538 (ruling C-16-8): a test that expects `found` checks the search, not the
    machine's speed. A busy machine slows the search inside the deadline; the test must still
    pass. Red while its deadline is one a slow search outlasts."""
    import mkc.rag.answer
    from tests.busy_machine import run_as_test, slow_down

    with monkeypatch.context() as busy:
        slowed = slow_down(busy, mkc.rag.answer, "find_legal_reasons", BUSY_SEARCH)
        run_as_test(test, request)
    assert slowed, "the busy machine slowed the search"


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
