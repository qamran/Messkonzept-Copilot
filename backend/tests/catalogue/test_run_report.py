"""MKC-30 (feature 42): `GET /api/runs/{id}/report`, admin only (new `mkc/api/runs.py`).

Pinned answer (assumptions in `handoff/lane-a.md`, "Red tests (MKC-30)"):

    {"run_id": 7, "state": "awaiting_approval", "total": 11,
     "items": {"queued": 2, "running": 1, ..., "failed": 3},   # every item state, 0 too
     "cost_eur": "0.012300",                                    # or a number
     "retries": 3, "validation_failures": 2}

- `items` counts the run's items per state and `total` all of them: they match the rows.
- `cost_eur` is the sum of the run's turn costs (`mkc.harness.limits.run_usage`).
- `retries` counts the run's failed model calls in `run_log` (kind `model`, not ok): each
  was retried, or ended its item or run.
- `validation_failures` counts the run's tool calls in `run_log` refused for their
  arguments (kind `tool`, error `invalid_args`).
"""

from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Run, RunLog, Turn
from mkc.harness.states import ItemState
from tests.review.desk import admin, client, token

STATES = {
    "queued": 2, "running": 1, "draft_saved": 1, "pending_approval": 1, "approved": 0,
    "committed": 2, "rejected": 1, "failed": 3,
}  # fmt: skip
COSTS = [Decimal("0.004100"), Decimal("0.003000"), Decimal("0.005200")]


def report_path(run_id: int) -> str:
    return f"/api/runs/{run_id}/report"


def _log(run_id: int, kind: str, ok: bool, error: str | None = None) -> RunLog:
    name = "model-x" if kind == "model" else "extract_text"
    return RunLog(run_id=run_id, item_id=None, step=1, kind=kind, name=name, ok=ok, error=error)


def a_run(sessions: sessionmaker[Session], states: dict[str, int] = STATES) -> int:
    """A run with `states` items, three turns with `COSTS`, and run_log rows: 3 failed and
    5 good model calls, 2 tool calls refused for their arguments, 1 failed and 4 good tool
    calls. A second run with items, turns and log rows of its own must not count."""
    with sessions.begin() as session:
        run = Run(state="awaiting_approval")
        other = Run(state="running")
        session.add_all([run, other])
        session.flush()
        items = [
            Item(run_id=run.id, concept_key=f"{state}-{n}", document_hash="sha256:doc",
                 task={}, state=state)
            for state, count in states.items()
            for n in range(count)
        ]  # fmt: skip
        noise = [
            Item(run_id=other.id, concept_key=f"o-{n}", document_hash="sha256:doc", task={},
                 state="failed")
            for n in range(4)
        ]  # fmt: skip
        session.add_all(items + noise)
        session.flush()
        session.add_all(
            [Turn(item_id=items[n].id, number=1, assistant={}, tool_results=[], cost_eur=c)
             for n, c in enumerate(COSTS)]
            + [Turn(item_id=noise[0].id, number=1, assistant={}, tool_results=[],
                    cost_eur=Decimal("9"))]
        )  # fmt: skip
        session.add_all(
            [_log(run.id, "model", False, "TransientModelError") for _ in range(3)]
            + [_log(run.id, "model", True) for _ in range(5)]
            + [_log(run.id, "tool", False, "invalid_args") for _ in range(2)]
            + [_log(run.id, "tool", False, "tool_failed")]
            + [_log(run.id, "tool", True) for _ in range(4)]
            + [_log(other.id, "model", False, "TransientModelError") for _ in range(7)]
            + [_log(other.id, "tool", False, "invalid_args") for _ in range(7)]
        )
        return run.id


def report(run_id: int, headers: dict[str, str] | None = None) -> Any:
    return client().get(report_path(run_id), headers=admin() if headers is None else headers)


def test_report_counts_match_items(sessions: sessionmaker[Session]) -> None:
    run_id = a_run(sessions)
    response = report(run_id)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["run_id"] == run_id
    assert body["state"] == "awaiting_approval"
    assert body["items"] == STATES
    assert set(body["items"]) == {s.value for s in ItemState}
    assert body["total"] == sum(STATES.values()) == sum(body["items"].values())


def test_report_counts_follow_the_items(sessions: sessionmaker[Session]) -> None:
    """Another mix: the counts come from the rows, not from a fixed shape."""
    mix = dict.fromkeys(STATES, 0) | {"committed": 4, "approved": 1}
    response = report(a_run(sessions, mix))
    assert response.status_code == 200, response.text
    assert response.json()["items"] == mix
    assert response.json()["total"] == 5


def test_report_cost_retries_and_validation_failures(sessions: sessionmaker[Session]) -> None:
    response = report(a_run(sessions))
    assert response.status_code == 200, response.text
    body = response.json()
    assert Decimal(str(body["cost_eur"])) == sum(COSTS)
    assert body["retries"] == 3
    assert body["validation_failures"] == 2


def test_report_of_an_empty_run(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        run = Run(state="done")
        session.add(run)
        session.flush()
        run_id = run.id
    response = report(run_id)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 0
    assert body["items"] == dict.fromkeys(STATES, 0)
    assert Decimal(str(body["cost_eur"])) == 0
    assert (body["retries"], body["validation_failures"]) == (0, 0)


def test_report_of_an_unknown_run_is_404(sessions: sessionmaker[Session]) -> None:
    run_id = a_run(sessions)
    assert report(run_id).status_code == 200  # the anchor: a known run is served
    assert report(run_id + 1000).status_code == 404


def test_report_is_admin_only(sessions: sessionmaker[Session]) -> None:
    run_id = a_run(sessions)
    assert report(run_id).status_code == 200  # the anchor
    assert report(run_id, headers={}).status_code == 401
    member = {"Authorization": f"Bearer {token(role='member')}"}
    assert report(run_id, headers=member).status_code == 403
    no_role = {"Authorization": f"Bearer {token(role=None)}"}
    assert report(run_id, headers=no_role).status_code == 403
