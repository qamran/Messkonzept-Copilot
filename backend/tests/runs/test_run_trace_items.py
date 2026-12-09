"""MKC-618: the trace route summarises each item of the run (the user, 09.12.2026: the flat
trace "provides no value"). `items` has one entry per item of the run, in the item's order:
`item_id`, `concept_key`, `state`, `failure_reason`, `model_calls`, `tool_calls`,
`failed_calls` (rows with `ok` false that are calls, not stops), `cost_eur` (the sum of its
rows' costs, "0.000000"-style, null with none), `latency_ms` (the sum) and `stop` (the name
of its stop row, else null). Each event also carries `cached` and `refused` from its detail.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, RunLog
from tests.runs.desk import add_run, admin, client


def _rows(sessions: sessionmaker[Session]) -> tuple[int, list[int]]:
    run_id = add_run(sessions, "approved", "failed", "pending_approval", state="stopped",
                     stop_reason="cost_limit")  # fmt: skip
    with sessions.begin() as session:
        ids = list(session.scalars(select(Item.id).where(Item.run_id == run_id).order_by(Item.id)))
        session.get(Item, ids[1]).failure_reason = "diagram unreadable after 3 tries"  # type: ignore[union-attr]

        def row(item: int | None, kind: str, name: str, ok: bool, cost: str | None = None,
                ms: int | None = None, **detail: bool) -> RunLog:  # fmt: skip
            return RunLog(run_id=run_id, item_id=item, step=1, kind=kind, name=name, ok=ok,
                          error=None if ok else "E", latency_ms=ms,
                          cost_eur=None if cost is None else Decimal(cost),
                          detail=detail or None)  # fmt: skip

        session.add_all([
            row(ids[0], "model", "m", True, "0.010000", 100),
            row(ids[0], "tool", "extract_text", True, ms=5, cached=True),
            row(ids[1], "model", "m", False, ms=50),
            row(ids[1], "model", "m", True, "0.020000", 200),
            row(ids[1], "tool", "read_diagram", False, ms=7, refused=True),
            row(ids[1], "stop", "item_failed", False),
            row(ids[2], "model", "m", True, "0.005000", 80),
            row(None, "stop", "cost_limit", False),
        ])  # fmt: skip
    return run_id, ids


def test_each_item_has_its_summary(sessions: sessionmaker[Session]) -> None:
    run_id, ids = _rows(sessions)
    body = client().get(f"/api/runs/{run_id}/trace", headers=admin()).json()
    items = {i["item_id"]: i for i in body["items"]}
    assert [i["item_id"] for i in body["items"]] == ids
    ok, failed, waiting = items[ids[0]], items[ids[1]], items[ids[2]]
    assert (ok["concept_key"], ok["state"], ok["failure_reason"]) == ("1", "approved", None)
    assert (ok["model_calls"], ok["tool_calls"], ok["failed_calls"]) == (1, 1, 0)
    assert Decimal(ok["cost_eur"]) == Decimal("0.01") and ok["latency_ms"] == 105
    assert failed["state"] == "failed"
    assert failed["failure_reason"] == "diagram unreadable after 3 tries"
    assert (failed["model_calls"], failed["tool_calls"], failed["failed_calls"]) == (2, 1, 2)
    assert Decimal(failed["cost_eur"]) == Decimal("0.02")
    assert failed["stop"] == "item_failed"
    assert waiting["stop"] is None and waiting["failed_calls"] == 0


def test_events_carry_cached_and_refused(sessions: sessionmaker[Session]) -> None:
    run_id, _ids = _rows(sessions)
    events = client().get(f"/api/runs/{run_id}/trace", headers=admin()).json()["events"]
    tool = [e for e in events if e["kind"] == "tool"]
    assert [(e["name"], e["cached"], e["refused"]) for e in tool] == [
        ("extract_text", True, False),
        ("read_diagram", False, True),
    ]
    assert [e["name"] for e in events if e["item_id"] is None] == ["cost_limit"]
