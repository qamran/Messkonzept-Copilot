"""MKC-40.2 (development agent): what the test agent's tests leave open.

- Ruling 8: each run in `GET /api/runs` carries `created_at`, so the page can show it when
  `started_at` is null (never a blank or a made-up time).
- Ruling 6: the Langfuse link is `<host>/trace/<trace id>`, Langfuse's own redirect to the
  trace in its project (`web/src/pages/trace/[traceId].tsx` in the Langfuse repo), so no
  project id setting is needed; a trailing slash on the host is dropped.
"""

from datetime import datetime
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from tests.review.desk import ISSUER, KEY, ORIGIN
from tests.runs.desk import RUNS, TRACE_ID, add_run, admin, client, run_list


def test_each_run_has_its_created_time(sessions: sessionmaker[Session]) -> None:
    add_run(sessions, "queued")
    response = client().get(RUNS, headers=admin())
    assert response.status_code == 200, response.text
    (run,) = run_list(response.json())
    assert run["started_at"] is None
    datetime.fromisoformat(run["created_at"])


def _client_with_host(host: str) -> TestClient:
    from mkc.api.app import create_app
    from mkc.config import Settings

    settings = Settings(
        clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN], cors_origins=[ORIGIN],
        langfuse_public_key="pk-lf-test", langfuse_secret_key="sk-lf-test",
        langfuse_base_url=host,
    )  # fmt: skip
    return TestClient(create_app(settings, key_resolver=lambda _t: KEY.public_key()))


def test_the_langfuse_link_is_the_trace_redirect(sessions: sessionmaker[Session]) -> None:
    run_id = add_run(sessions, "queued", trace_id=TRACE_ID)
    api = _client_with_host("https://langfuse.example/")
    trace: Any = api.get(f"{RUNS}/{run_id}/trace", headers=admin()).json()
    assert trace["langfuse_url"] == f"https://langfuse.example/trace/{TRACE_ID}"
    (run,) = run_list(api.get(RUNS, headers=admin()).json())
    assert run["langfuse_url"] == trace["langfuse_url"]
