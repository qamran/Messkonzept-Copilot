"""MKC-40 (coordinator rulings of 02.12.2026 on PR #331):

- A baseline run stores no turns: its cost and steps come from `run_log`, where the baseline
  records its model calls (as `mkc run status` reads them). Cost is the sum of its model
  rows' costs, steps the model calls that succeeded. Never a 0 that the source didn't count.
- `GET /api/runs/limits`: the configured run cost limit, so the page's start dialog names
  it without hard-coding it. Admin only.
"""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import RunLog
from tests.review.desk import ISSUER, KEY, ORIGIN
from tests.runs.desk import RUNS, add_run, admin, client, member, run_list

LIMITS = f"{RUNS}/limits"


def test_a_baseline_run_counts_its_model_calls_from_run_log(
    sessions: sessionmaker[Session],
) -> None:
    run_id = add_run(sessions, "committed", mode="baseline")
    other = add_run(sessions, "committed", mode="baseline")
    rows = [("model", True, "0.010000"), ("tool", True, None), ("model", False, None),
            ("model", True, "0.020000"), ("stop", False, None)]  # fmt: skip
    with sessions.begin() as session:
        for step, (kind, ok, cost) in enumerate(rows, start=1):
            session.add(RunLog(run_id=run_id, step=step, kind=kind, name="x", ok=ok,
                               cost_eur=None if cost is None else Decimal(cost)))  # fmt: skip
        session.add(RunLog(run_id=other, step=1, kind="model", name="x", ok=True,
                           cost_eur=Decimal("5")))  # fmt: skip
    response = client().get(RUNS, headers=admin())
    assert response.status_code == 200, response.text
    by_id = {r["id"]: r for r in run_list(response.json())}
    assert Decimal(str(by_id[run_id]["cost_eur"])) == Decimal("0.03")
    assert by_id[run_id]["steps"] == 2
    assert Decimal(str(by_id[other]["cost_eur"])) == Decimal("5")
    assert by_id[other]["steps"] == 1


def _client(max_cost: str) -> TestClient:
    from mkc.api.app import create_app
    from mkc.config import Settings

    settings = Settings(
        clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN], cors_origins=[ORIGIN],
        run_max_cost_eur=Decimal(max_cost),
    )  # fmt: skip
    return TestClient(create_app(settings, key_resolver=lambda _t: KEY.public_key()))


def test_the_limits_route_gives_the_configured_cost_limit(
    sessions: sessionmaker[Session],
) -> None:
    api = _client("1.25")
    response = api.get(LIMITS, headers=admin())
    assert response.status_code == 200, response.text
    assert Decimal(str(response.json()["max_cost_eur"])) == Decimal("1.25")
    assert api.get(LIMITS).status_code == 401
    assert api.get(LIMITS, headers=member()).status_code == 403
