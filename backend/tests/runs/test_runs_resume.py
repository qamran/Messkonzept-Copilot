"""MKC-40 (feature 57, ruling 4): `POST /api/runs/{id}/resume` is `mkc run resume`'s path.

A `stopped` run goes back to `running` (edge `stopped -> running`): stop reason and
`started_at` cleared, the items as they were. A run in a state that can't resume gets a 409
with the reason; an unknown id a 404. `running` and `waiting_for_database` are not pinned
here (the CLI accepts both without a change).
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Run
from tests.runs.desk import RUNS, add_run, admin, client, member

pytestmark = pytest.mark.usefixtures("no_model")


def resume_path(run_id: int) -> str:
    return f"{RUNS}/{run_id}/resume"


def stopped_run(sessions: sessionmaker[Session]) -> int:
    run_id = add_run(sessions, "committed", "running", "queued", state="stopped",
                     stop_reason="cost_limit")  # fmt: skip
    with sessions.begin() as session:
        session.get_one(Run, run_id).started_at = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    return run_id


def row(sessions: sessionmaker[Session], run_id: int) -> tuple[str, str | None, datetime | None]:
    with sessions() as session:
        run = session.get_one(Run, run_id)
        return run.state, run.stop_reason, run.started_at


def item_states(sessions: sessionmaker[Session], run_id: int) -> list[str]:
    with sessions() as session:
        items = session.query(Item).filter_by(run_id=run_id).order_by(Item.id)
        return [i.state for i in items]


def test_resume_brings_a_stopped_run_back(sessions: sessionmaker[Session]) -> None:
    run_id = stopped_run(sessions)
    response = client().post(resume_path(run_id), headers=admin())
    assert response.status_code == 200, response.text
    assert response.json()["state"] == "running"
    assert row(sessions, run_id) == ("running", None, None)
    assert item_states(sessions, run_id) == ["committed", "running", "queued"]


@pytest.mark.parametrize("state", ["done", "awaiting_approval"])
def test_a_run_that_cant_resume_is_409_with_the_reason(
    sessions: sessionmaker[Session], state: str
) -> None:
    run_id = add_run(sessions, "committed", state=state)
    response = client().post(resume_path(run_id), headers=admin())
    assert response.status_code == 409, response.text
    assert state in response.json()["detail"]
    assert row(sessions, run_id) == (state, None, None)


def test_an_unknown_run_is_404(sessions: sessionmaker[Session]) -> None:
    run_id = stopped_run(sessions)
    api = client()
    assert api.post(resume_path(run_id), headers=admin()).status_code == 200  # the anchor
    response = api.post(resume_path(run_id + 1000), headers=admin())
    assert response.status_code == 404
    assert str(run_id + 1000) in response.json()["detail"]


def test_resume_is_admin_only(sessions: sessionmaker[Session]) -> None:
    run_id = stopped_run(sessions)
    api = client()
    assert api.post(resume_path(run_id)).status_code == 401
    assert api.post(resume_path(run_id), headers=member()).status_code == 403
    assert row(sessions, run_id)[:2] == ("stopped", "cost_limit")
    assert api.post(resume_path(run_id), headers=admin()).status_code == 200  # the anchor
