"""MKC-40 mutation pass (test agent): tests that kill the survivors with a real gap.

- B2: Langfuse counts as configured only with both keys (`LangfuseSink.from_settings`); one
  key alone gives no link.
- B21: `POST /api/runs` refuses an unknown field (a 422, no run), so a client that sends,
  say, `inline` is told, not silently queued.
- S1: `start_run` itself refuses neither or both sources, before it writes anything.
- S8, S14: resuming a `running` or `waiting_for_database` run changes nothing and answers
  200 (as `mkc run resume`); the answer names the state before and the stop reason.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Run
from tests.review.desk import ISSUER, KEY, ORIGIN
from tests.runs.desk import LANGFUSE_HOST, RUNS, TRACE_ID, add_run, admin, run_list

pytestmark = pytest.mark.usefixtures("no_model")

ITEMS: list[dict[str, Any]] = [{"concept_key": "MK-1", "document_hash": "sha256:doc", "task": {}}]


def _one_key_client(**keys: str) -> TestClient:
    from mkc.api.app import create_app
    from mkc.config import Settings

    settings = Settings(
        clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN], cors_origins=[ORIGIN],
        langfuse_base_url=LANGFUSE_HOST, **keys,
    )  # fmt: skip
    return TestClient(create_app(settings, key_resolver=lambda _t: KEY.public_key()))


@pytest.mark.parametrize(
    "keys",
    [
        {"langfuse_public_key": "pk-lf-test", "langfuse_secret_key": ""},
        {"langfuse_public_key": "", "langfuse_secret_key": "sk-lf-test"},
    ],
    ids=["public-only", "secret-only"],
)
def test_one_langfuse_key_alone_gives_no_link(
    sessions: sessionmaker[Session], keys: dict[str, str]
) -> None:
    run_id = add_run(sessions, "queued", trace_id=TRACE_ID)
    api = _one_key_client(**keys)
    trace = api.get(f"{RUNS}/{run_id}/trace", headers=admin())
    assert trace.status_code == 200, trace.text
    assert trace.json()["langfuse_url"] is None
    (run,) = run_list(api.get(RUNS, headers=admin()).json())
    assert run["langfuse_url"] is None


def test_an_unknown_start_field_is_422_and_creates_nothing(
    sessions: sessionmaker[Session],
) -> None:
    from tests.runs.desk import client

    api = client()
    response = api.post(RUNS, json={"items": ITEMS, "inline": True}, headers=admin())
    assert response.status_code == 422, response.text
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Run)) == 0
    assert api.post(RUNS, json={"items": ITEMS}, headers=admin()).status_code == 201


@pytest.mark.parametrize("sources", ["neither", "both"])
def test_start_run_refuses_neither_or_both_sources(
    sessions: sessionmaker[Session], sources: str
) -> None:
    from mkc.config import Settings
    from mkc.harness.mode import HarnessMode
    from mkc.harness.start import ItemSpec, start_run

    def no_documents(*_args: object) -> Any:
        raise AssertionError("no fetch for a refused start")

    specs = [ItemSpec.model_validate(i) for i in ITEMS] if sources == "both" else None
    operator = "stromnetz-berlin" if sources == "both" else None
    with pytest.raises(ValueError, match="exactly one"):
        start_run(Settings(), sessions, mode=HarnessMode.FULL, make_documents=no_documents,
                  specs=specs, operator=operator)  # fmt: skip
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Run)) == 0


@pytest.mark.parametrize("state", ["running", "waiting_for_database"])
def test_resuming_a_live_run_changes_nothing(sessions: sessionmaker[Session], state: str) -> None:
    from tests.runs.desk import client

    run_id = add_run(sessions, "running", state=state)
    response = client().post(f"{RUNS}/{run_id}/resume", headers=admin())
    assert response.status_code == 200, response.text
    assert response.json()["state"] == state
    assert response.json()["was"] == state
    with sessions() as session:
        assert session.get_one(Run, run_id).state == state


def test_the_resume_answer_names_the_state_before_and_the_reason(
    sessions: sessionmaker[Session],
) -> None:
    from tests.runs.desk import client

    run_id = add_run(sessions, "queued", state="stopped", stop_reason="cost_limit")
    response = client().post(f"{RUNS}/{run_id}/resume", headers=admin())
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["state"], body["was"], body["stop_reason"]) == (
        "running", "stopped", "cost_limit",
    )  # fmt: skip
