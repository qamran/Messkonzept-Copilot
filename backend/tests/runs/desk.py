"""Helpers for the MKC-40 tests: the API client, admin headers, synthetic runs.

Pinned HTTP interface (coordinator rulings 1 to 7; the rest is in `handoff/lane-e.md`,
"Red tests (MKC-40)"):

- `GET /api/runs`: the runs newest first, a JSON list (or `{"runs": [...]}`), each with
  `id`, `operator`, `mode`, `state`, `stop_reason`, `cost_eur`, `steps`, `items` (every item
  state, 0 too), `started_at`, `updated_at`, `trace_id` and `langfuse_url`.
- `POST /api/runs` `{operator | items, mode?}`: `mkc run start`'s path; 200 or 201 with `id`.
- `POST /api/runs/{id}/resume`: `mkc run resume`'s path; 409 with the reason, 404 unknown.
- `GET /api/runs/{id}/trace`: `run_id`, `trace_id`, `langfuse_url`, `events` (one per
  `run_log` row, in order: `kind`, `name`, `at`, `cost_eur`, `ok`).
- `GET /api/admin/usage`: `database_bytes`, `storage_bytes` (null when unknown).

Every route is admin only (401 without a token, 403 without the admin role).
"""

from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Run, Turn
from tests.review.desk import ISSUER, KEY, ORIGIN, admin, token

__all__ = ["admin", "token"]

RUNS = "/api/runs"
USAGE = "/api/admin/usage"
LANGFUSE_HOST = "https://langfuse.example"
TRACE_ID = "0af7651916cd43dd8448eb211c80319c"


def client(*, langfuse: bool = False) -> TestClient:
    """The API with Clerk faked by our key. `langfuse`: both Langfuse keys and the host set
    (the rule of `LangfuseSink.from_settings`); otherwise both keys empty."""
    from mkc.api.app import create_app
    from mkc.config import Settings

    keys: dict[str, Any] = (
        {"langfuse_public_key": "pk-lf-test", "langfuse_secret_key": "sk-lf-test",
         "langfuse_base_url": LANGFUSE_HOST}
        if langfuse
        else {"langfuse_public_key": "", "langfuse_secret_key": ""}
    )  # fmt: skip
    settings = Settings(
        clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN], cors_origins=[ORIGIN], **keys
    )
    app = create_app(settings, key_resolver=lambda _t: KEY.public_key())
    return TestClient(app)


def member() -> dict[str, str]:
    return {"Authorization": f"Bearer {token(role='member')}"}


def run_list(body: Any) -> list[dict[str, Any]]:
    """`GET /api/runs` as a list, whether it is the body or its `runs`."""
    return body if isinstance(body, list) else body["runs"]


def add_run(
    sessions: sessionmaker[Session],
    *item_states: str,
    state: str = "running",
    stop_reason: str | None = None,
    mode: str = "full",
    trace_id: str | None = None,
    operator: str | None = "stromnetz-berlin",
    costs: tuple[str, ...] = (),
) -> int:
    """A run with one item per state (its task names `operator`) and one turn per cost, on
    the first item. Returns the run id."""
    with sessions.begin() as session:
        run = Run(state=state, stop_reason=stop_reason, mode=mode, trace_id=trace_id)
        session.add(run)
        session.flush()
        task = {"operator_id": operator} if operator else {}
        items = [
            Item(run_id=run.id, concept_key=f"{n}", document_hash="sha256:doc", task=task,
                 state=s)
            for n, s in enumerate(item_states, start=1)
        ]  # fmt: skip
        session.add_all(items)
        session.flush()
        session.add_all(
            Turn(item_id=items[0].id, number=n, assistant={}, tool_results=[],
                 cost_eur=Decimal(c))
            for n, c in enumerate(costs, start=1)
        )  # fmt: skip
        return run.id
