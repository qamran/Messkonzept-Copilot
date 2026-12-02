"""MKC-40 (feature 57, ruling 2): `GET /api/runs`, the runs newest first, admin only.

Each run carries id, operator, mode, state, stop reason, cost in EUR, steps, item counts by
state, started/updated times and the trace id. Cost and steps come from the stored turns
(`mkc.harness.limits.run_usage`, as `mkc run status` and the run report count them). The
operator is the one the items' tasks name (`task.operator_id`, as `mkc run start
--operator` writes it); a run without items has none.
"""

from decimal import Decimal

from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.states import ItemState
from tests.runs.desk import RUNS, TRACE_ID, add_run, admin, client, member, run_list

FIELDS = {
    "id", "operator", "mode", "state", "stop_reason", "cost_eur", "steps", "items",
    "started_at", "updated_at", "trace_id",
}  # fmt: skip


def test_lists_every_run_newest_first(sessions: sessionmaker[Session]) -> None:
    first = add_run(sessions, "queued")
    second = add_run(sessions, "committed", state="done")
    third = add_run(sessions, state="stopped", stop_reason="cost_limit")
    response = client().get(RUNS, headers=admin())
    assert response.status_code == 200, response.text
    assert [r["id"] for r in run_list(response.json())] == [third, second, first]


def test_each_run_has_the_pinned_fields(sessions: sessionmaker[Session]) -> None:
    run_id = add_run(
        sessions, "queued", "running", "committed", "committed", "failed",
        state="stopped", stop_reason="cost_limit", mode="full", trace_id=TRACE_ID,
        costs=("0.004100", "0.003000", "0.005200"),
    )  # fmt: skip
    response = client().get(RUNS, headers=admin())
    assert response.status_code == 200, response.text
    (run,) = run_list(response.json())
    assert set(run) >= FIELDS, FIELDS - set(run)
    assert run["id"] == run_id
    assert run["operator"] == "stromnetz-berlin"
    assert (run["mode"], run["state"], run["stop_reason"]) == ("full", "stopped", "cost_limit")
    assert Decimal(str(run["cost_eur"])) == Decimal("0.012300")
    assert run["steps"] == 3
    assert run["trace_id"] == TRACE_ID
    expected = dict.fromkeys((s.value for s in ItemState), 0)
    expected |= {"queued": 1, "running": 1, "committed": 2, "failed": 1}
    assert run["items"] == expected
    assert run["updated_at"]


def test_counts_cost_and_steps_are_per_run(sessions: sessionmaker[Session]) -> None:
    """A second run's items and turns never count for the first."""
    mine = add_run(sessions, "queued", costs=("0.100000",))
    other = add_run(sessions, "failed", "failed", costs=("1.000000", "2.000000"))
    response = client().get(RUNS, headers=admin())
    assert response.status_code == 200, response.text
    by_id = {r["id"]: r for r in run_list(response.json())}
    assert Decimal(str(by_id[mine]["cost_eur"])) == Decimal("0.1")
    assert by_id[mine]["steps"] == 1
    assert by_id[mine]["items"]["queued"] == 1 and by_id[mine]["items"]["failed"] == 0
    assert Decimal(str(by_id[other]["cost_eur"])) == Decimal("3")
    assert by_id[other]["steps"] == 2
    assert by_id[other]["items"]["failed"] == 2


def test_a_run_without_items_or_turns(sessions: sessionmaker[Session]) -> None:
    run_id = add_run(sessions, operator=None)
    response = client().get(RUNS, headers=admin())
    assert response.status_code == 200, response.text
    (run,) = run_list(response.json())
    assert run["id"] == run_id
    assert run["operator"] is None
    assert Decimal(str(run["cost_eur"])) == 0 and run["steps"] == 0
    assert sum(run["items"].values()) == 0
    assert run["stop_reason"] is None and run["trace_id"] is None


def test_the_list_is_admin_only(sessions: sessionmaker[Session]) -> None:
    add_run(sessions, "queued")
    api = client()
    assert api.get(RUNS, headers=admin()).status_code == 200  # the anchor
    assert api.get(RUNS).status_code == 401
    assert api.get(RUNS, headers=member()).status_code == 403
