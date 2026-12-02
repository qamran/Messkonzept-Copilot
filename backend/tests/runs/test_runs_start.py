"""MKC-40 (feature 57, ruling 3): `POST /api/runs` starts a run the way `mkc run start` does.

Same function, no second code path: the API creates the run row and its `queued` items and
returns; the worker executes it. The API process never calls a model (the `no_model`
fixture fails any model client or executor built here). With `operator`, the run-level
fetch and segment go through `mkc.cli.make_documents`, the seam `mkc run start --operator`
uses, faked here as in `tests/extraction/test_run_operations.py`.

Body: exactly one of `operator` (an operator id) and `items` (the `--items` file's
entries: `concept_key`, `document_hash`, `task`), and an optional `mode`.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.db.models import Item, Run, Turn
from tests.extraction.conftest import (
    OPERATOR_ID,
    URL_OK,
    FakeGet,
    MemoryStore,
    berlin_pages,
    make_pdf,
    operators,
)
from tests.runs.desk import RUNS, admin, client, member

pytestmark = pytest.mark.usefixtures("no_model")

ITEMS: list[dict[str, Any]] = [
    {"concept_key": "MK-1", "document_hash": "sha256:doc",
     "task": {"operator": "Stadtwerke Musterstadt", "concept_key": "MK-1", "region": "page 3"}},
    {"concept_key": "MK-2", "document_hash": "sha256:doc",
     "task": {"operator": "Stadtwerke Musterstadt", "concept_key": "MK-2", "region": "page 4"}},
]  # fmt: skip


def fake_documents(monkeypatch: pytest.MonkeyPatch, url: str = URL_OK) -> None:
    """`mkc.cli.make_documents` with the fake getter (a 3-concept PDF at `url`)."""
    from mkc.extraction.operations import DocumentOps

    get = FakeGet([(url, make_pdf(berlin_pages(["1", "2a", "3"])))])
    store = MemoryStore()
    monkeypatch.setattr(
        "mkc.cli.make_documents",
        lambda settings, s: DocumentOps(s, store, get=get, operators=operators()),
    )


def start(body: dict[str, Any], headers: dict[str, str] | None = None) -> Any:
    return client().post(RUNS, json=body, headers=admin() if headers is None else headers)


def run_and_items(sessions: sessionmaker[Session], run_id: int) -> tuple[Any, list[Any]]:
    """What a worker sees of a run: its row and its items, without ids and times."""
    with sessions() as session:
        run = session.get_one(Run, run_id)
        items = session.scalars(select(Item).where(Item.run_id == run_id).order_by(Item.id))
        return (
            (run.state, run.mode, run.stop_reason, run.lease_owner, run.trace_id),
            [(i.concept_key, i.document_hash, i.task, i.state, i.failure_reason) for i in items],
        )


def count(sessions: sessionmaker[Session], model: Any) -> int:
    with sessions() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


def test_start_from_items_creates_a_queued_run(sessions: sessionmaker[Session]) -> None:
    response = start({"items": ITEMS})
    assert response.status_code in (200, 201), response.text
    run_id = response.json()["id"]
    run, items = run_and_items(sessions, run_id)
    assert run == ("running", "full", None, None, None)  # not leased: the worker takes it
    assert [(i[0], i[3]) for i in items] == [("MK-1", "queued"), ("MK-2", "queued")]
    assert count(sessions, Turn) == 0  # nothing ran in the API process


def test_start_takes_the_mode(sessions: sessionmaker[Session]) -> None:
    response = start({"items": ITEMS, "mode": "baseline"})
    assert response.status_code in (200, 201), response.text
    assert run_and_items(sessions, response.json()["id"])[0][1] == "baseline"


def test_the_api_and_the_cli_create_the_same_run(
    engine: Engine, sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    """One code path: the same items give the same run and items, field for field."""
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump(ITEMS), encoding="utf-8")
    from mkc.cli import app

    result = CliRunner().invoke(app, ["run", "start", "--items", str(path), "--mode", "full"])
    assert result.exit_code == 0, result.output
    match = re.search(r"run (\d+) created", result.output)
    assert match, result.output
    response = start({"items": ITEMS, "mode": "full"})
    assert response.status_code in (200, 201), response.text
    assert run_and_items(sessions, response.json()["id"]) == run_and_items(
        sessions, int(match.group(1))
    )


def test_start_from_an_operator_queues_one_item_per_concept(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_documents(monkeypatch)
    response = start({"operator": OPERATOR_ID})
    assert response.status_code in (200, 201), response.text
    run, items = run_and_items(sessions, response.json()["id"])
    assert run[0] == "running"
    assert [(i[0], i[3]) for i in items] == [("1", "queued"), ("2a", "queued"), ("3", "queued")]
    assert all(i[2]["operator_id"] == OPERATOR_ID for i in items)


def test_a_failed_fetch_creates_no_run(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_documents(monkeypatch, url="https://evil.example/x.pdf")
    response = start({"operator": OPERATOR_ID})
    assert 400 <= response.status_code < 600 and response.status_code != 500, response.text
    assert "fetch_document" in str(response.json()["detail"])
    assert count(sessions, Run) == 0


@pytest.mark.parametrize(
    "body",
    [{}, {"operator": OPERATOR_ID, "items": ITEMS}, {"items": ITEMS, "mode": "turbo"}],
    ids=["neither", "both", "bad-mode"],
)
def test_a_bad_body_is_422_and_creates_nothing(
    sessions: sessionmaker[Session], body: dict[str, Any]
) -> None:
    assert start(body).status_code == 422
    assert count(sessions, Run) == 0
    assert start({"items": ITEMS}).status_code in (200, 201)  # the anchor


def test_start_is_admin_only(sessions: sessionmaker[Session]) -> None:
    assert start({"items": ITEMS}, headers={}).status_code == 401
    assert start({"items": ITEMS}, headers=member()).status_code == 403
    assert count(sessions, Run) == 0
    assert start({"items": ITEMS}).status_code in (200, 201)  # the anchor
