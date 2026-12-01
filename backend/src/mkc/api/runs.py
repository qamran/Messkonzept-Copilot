"""The run report (MKC-30.4, feature 42, decision 103): admin only.

`GET /api/runs/{run_id}/report` answers, from the rows (nothing is stored for it):

- `run_id`, `state`, `total` and `items`: the run's items per state, every state, 0 too;
- `cost_eur`: the sum of the run's turn costs (`run_usage`), as a decimal string;
- `retries`: the run's failed model calls in `run_log` (kind `model`, not ok): each was
  retried, or ended its item or run;
- `validation_failures`: the run's tool calls refused for their arguments (kind `tool`,
  error `invalid_args`).

A baseline run stores no turns, so its `cost_eur` is 0; `mkc run status` reads its cost
from `run_log`. 401 without a token, 403 without the admin role, 404 for an unknown run.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mkc.api.auth import User, require_admin
from mkc.db.models import Item, Run, RunLog
from mkc.db.session import get_engine
from mkc.harness.limits import run_usage
from mkc.harness.states import ItemState

router = APIRouter(prefix="/api/runs", tags=["runs"])

Admin = Annotated[User, Depends(require_admin)]


def _count(session: Session, run_id: int, *conditions: Any) -> int:
    return (
        session.scalar(select(func.count(RunLog.id)).where(RunLog.run_id == run_id, *conditions))
        or 0
    )


@router.get("/{run_id}/report")
def report(run_id: int, _admin: Admin) -> dict[str, Any]:
    """Counts, cost, retries and validation failures of run `run_id`."""
    with Session(get_engine()) as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no run {run_id}")
        rows = session.execute(
            select(Item.state, func.count(Item.id))
            .where(Item.run_id == run_id)
            .group_by(Item.state)
        ).all()
        items = dict.fromkeys((s.value for s in ItemState), 0)
        items.update({state: count for state, count in rows})
        return {
            "run_id": run.id,
            "state": run.state,
            "total": sum(items.values()),
            "items": items,
            "cost_eur": str(run_usage(session, run_id).cost_eur),
            "retries": _count(session, run_id, RunLog.kind == "model", RunLog.ok.is_(False)),
            "validation_failures": _count(
                session, run_id, RunLog.kind == "tool", RunLog.error == "invalid_args"
            ),
        }
