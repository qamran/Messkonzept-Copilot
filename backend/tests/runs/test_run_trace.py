"""MKC-40 (feature 58, ruling 5): `GET /api/runs/{id}/trace`, the run's timeline, admin only.

The timeline is the run's `run_log` rows in order (the tracer writes one row per model call
attempt, tool call, stop, outage and retrieval; the stored turns hold the same calls, so
each call shows once, never once from each source). Each event has `kind`, `name`, `at` (the
row's time), `cost_eur` (null where unknown) and `ok`. A turn with no `run_log` row (a run
traced before MKC-19) is not pinned here.

The Langfuse link: when Langfuse is configured (both keys set, as
`LangfuseSink.from_settings` requires) and the run has a trace id, `langfuse_url` is a URL
on the configured host naming the trace id, here and in `GET /api/runs`. Otherwise it is
null: no link, never a broken one.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, RunLog, Turn
from mkc.models.types import Message, ToolCall
from tests.runs.desk import (
    LANGFUSE_HOST,
    RUNS,
    TRACE_ID,
    add_run,
    admin,
    client,
    member,
    run_list,
)

TIMELINE = [
    ("model", "openrouter/model-x", True, "0.004100"),
    ("tool", "extract_text", True, None),
    ("model", "openrouter/model-x", False, None),
    ("model", "openrouter/model-x", True, "0.003000"),
    ("tool", "save_draft", True, None),
    ("stop", "cost_limit", False, None),
]


def trace_path(run_id: int) -> str:
    return f"{RUNS}/{run_id}/trace"


def stored_turn(item_id: int, number: int, tool: str, cost: str) -> Turn:
    """A turn as `save_turn` stores it: the assistant message with one call, its result."""
    call = ToolCall(id=f"c{number}", name=tool, args={})
    message = Message(role="assistant", content="", tool_calls=[call])
    return Turn(item_id=item_id, number=number, assistant=message.model_dump(mode="json"),
                tool_results=[{"tool_call_id": call.id, "name": tool, "result": {"ok": True}}],
                cost_eur=Decimal(cost))  # fmt: skip


def traced_run(sessions: sessionmaker[Session], trace_id: str | None = TRACE_ID) -> int:
    """A stopped run with the `TIMELINE` rows in `run_log`, and another run's rows between
    them that must not show. Its item also has the two stored turns of the same calls (the
    model replies that asked for `extract_text` and `save_draft`): they hold calls the
    `run_log` rows already show, so they must not show a second time."""
    run_id = add_run(sessions, "failed", state="stopped", stop_reason="cost_limit",
                     trace_id=trace_id)  # fmt: skip
    other = add_run(sessions, "queued")
    with sessions.begin() as session:
        item_id = session.scalars(select(Item.id).where(Item.run_id == run_id)).one()
        session.add_all([stored_turn(item_id, 1, "extract_text", "0.004100"),
                         stored_turn(item_id, 2, "save_draft", "0.003000")])  # fmt: skip
        for step, (kind, name, ok, cost) in enumerate(TIMELINE, start=1):
            session.add(RunLog(run_id=run_id, item_id=None, step=step, kind=kind, name=name,
                               ok=ok, error=None if ok else "TransientModelError",
                               cost_eur=None if cost is None else Decimal(cost)))  # fmt: skip
            session.add(RunLog(run_id=other, item_id=None, step=step, kind="tool",
                               name="noise", ok=True))  # fmt: skip
    return run_id


def trace(run_id: int, *, langfuse: bool = False, headers: dict[str, str] | None = None) -> Any:
    api = client(langfuse=langfuse)
    return api.get(trace_path(run_id), headers=admin() if headers is None else headers)


def test_the_timeline_is_the_runs_calls_in_order(sessions: sessionmaker[Session]) -> None:
    run_id = traced_run(sessions)
    response = trace(run_id)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["run_id"] == run_id
    assert body["trace_id"] == TRACE_ID
    events = body["events"]
    assert [(e["kind"], e["name"], e["ok"]) for e in events] == [t[:3] for t in TIMELINE]
    costs = [None if e["cost_eur"] is None else Decimal(str(e["cost_eur"])) for e in events]
    assert costs == [None if t[3] is None else Decimal(t[3]) for t in TIMELINE]
    for event in events:
        datetime.fromisoformat(event["at"])


def test_a_run_without_calls_has_an_empty_timeline(sessions: sessionmaker[Session]) -> None:
    run_id = add_run(sessions, "queued")
    response = trace(run_id)
    assert response.status_code == 200, response.text
    assert response.json()["events"] == []


def test_an_unknown_run_is_404(sessions: sessionmaker[Session]) -> None:
    run_id = traced_run(sessions)
    assert trace(run_id).status_code == 200  # the anchor
    response = trace(run_id + 1000)
    assert response.status_code == 404
    assert str(run_id + 1000) in response.json()["detail"]


def test_the_trace_is_admin_only(sessions: sessionmaker[Session]) -> None:
    run_id = traced_run(sessions)
    assert trace(run_id).status_code == 200  # the anchor
    assert trace(run_id, headers={}).status_code == 401
    assert trace(run_id, headers=member()).status_code == 403


def test_with_langfuse_the_run_links_to_its_trace(sessions: sessionmaker[Session]) -> None:
    run_id = traced_run(sessions)
    response = trace(run_id, langfuse=True)
    assert response.status_code == 200, response.text
    url = response.json()["langfuse_url"]
    assert isinstance(url, str) and url.startswith(LANGFUSE_HOST + "/"), url
    assert TRACE_ID in url
    listed = client(langfuse=True).get(RUNS, headers=admin())
    assert listed.status_code == 200, listed.text
    (run,) = [r for r in run_list(listed.json()) if r["id"] == run_id]
    assert run["langfuse_url"] == url


def test_without_langfuse_there_is_no_link(sessions: sessionmaker[Session]) -> None:
    run_id = traced_run(sessions)
    response = trace(run_id, langfuse=False)
    assert response.status_code == 200, response.text  # the anchor
    assert response.json()["langfuse_url"] is None
    listed = client(langfuse=False).get(RUNS, headers=admin())
    assert listed.status_code == 200, listed.text
    assert all(r["langfuse_url"] is None for r in run_list(listed.json()))


def test_a_run_without_a_trace_id_has_no_link(sessions: sessionmaker[Session]) -> None:
    run_id = traced_run(sessions, trace_id=None)
    response = trace(run_id, langfuse=True)
    assert response.status_code == 200, response.text  # the anchor
    assert response.json()["trace_id"] is None
    assert response.json()["langfuse_url"] is None
