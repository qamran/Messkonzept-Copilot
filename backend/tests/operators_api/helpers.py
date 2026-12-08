"""MKC-595.15 (issue #610): shared helpers of the "Operators and sources" tests.

A plain module, not a `conftest.py` (a conftest selects the full suite, decision 279): the
test modules import the fixtures `engine` and `api` and the helpers by name.

The pinned interface is in `test_api.py`'s docstring. All data is synthetic: records,
document hashes and runs are made up; no PDF is fetched (no network, no model call).
"""

import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from mkc.api.app import create_app
from mkc.config import Settings
from mkc.db.models import Item, Messkonzept, Operator, Run, SourceDocument
from mkc.harness.drafts import body_hash
from tests.advisor.test_rules_api import ISSUER, KEY, ORIGIN
from tests.catalogue.shelf import Rec

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
OPERATORS_YAML = Path(__file__).resolve().parents[2] / "data" / "operators.yaml"

ROUTE = "/api/operators"

BERLIN = "stromnetz-berlin"
SACHSEN = "sachsennetze"
NEW_NETZ = "new-netz"
MUSTER = "musterstadt-netz"
"""A fictional operator: not in the repo's `operators.yaml`, no segmenter."""

TABLES = (
    "run_log, turn, review_decision, approval, draft, item, run, tool_cache, gold_item,"
    " source_document, operator, blob"
)


def yaml_entries() -> list[dict[str, Any]]:
    """The repo's `operators.yaml` entries as written, in file order."""
    data: dict[str, Any] = yaml.safe_load(OPERATORS_YAML.read_text(encoding="utf-8"))
    entries: list[dict[str, Any]] = data["operators"]
    return entries


@pytest.fixture
def engine(database_env: URL) -> Iterator[Engine]:
    """The test database at head, with every table these tests write emptied."""
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        tables = TABLES
        for optional in ("messkonzept", "messkonzept_revision"):
            found = conn.execute(text(f"select to_regclass('{optional}')")).scalar()
            tables += f", {optional}" if found is not None else ""
        conn.execute(text(f"truncate {tables} restart identity cascade"))
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def sessions(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine)


@pytest.fixture
def api(engine: Engine) -> TestClient:
    """The app over the emptied test database (the operators file as the environment names
    it: set `MKC_OPERATORS_FILE` before this fixture runs to use another file)."""
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    return TestClient(create_app(settings, key_resolver=lambda _t: KEY.public_key()))


def records(sessions: sessionmaker[Session], operator: str, count: int) -> None:
    """`count` committed catalogue rows whose body names `operator` (synthetic)."""
    with sessions.begin() as session:
        for n in range(count):
            body = Rec(operator, f"9.{n}", f"Synthetic concept {n}", n + 1).body()
            session.add(
                Messkonzept(
                    document_hash=hashlib.sha256(operator.encode()).hexdigest(),
                    concept_key=f"9.{n}",
                    body=body,
                    body_hash=body_hash(body),
                    approved_by="user_synthetic_approver",
                    approved_at=datetime(2026, 12, 2, 9, 0, tzinfo=UTC),
                )
            )


def operator_row(session: Session, operator: str, url: str) -> None:
    if session.get(Operator, operator) is None:
        name = f"{operator} (synthetic)"
        session.add(Operator(id=operator, name=name, voltage_level="NS", url=url))
        session.flush()


def document(
    sessions: sessionmaker[Session], operator: str, edition: int, sha256: str, fetched_at: datetime
) -> None:
    """A fetched edition of `operator` (a `source_document` row; no bytes stored)."""
    url = f"https://www.example.test/{operator}-{edition}.pdf"
    with sessions.begin() as session:
        operator_row(session, operator, url)
        session.add(
            SourceDocument(
                operator_id=operator,
                edition=edition,
                url=url,
                sha256=sha256,
                page_count=3,
                fetched_at=fetched_at,
            )
        )


def run(
    sessions: sessionmaker[Session], operator: str, state: str, started_at: datetime | None
) -> int:
    """A run with one item for `operator` (`task.operator_id`, as `start_run` writes it);
    returns the run id."""
    with sessions.begin() as session:
        row = Run(state=state, started_at=started_at)
        session.add(row)
        session.flush()
        session.add(
            Item(
                run_id=row.id,
                concept_key=f"{operator}:1",
                document_hash="f" * 64,
                task={"operator_id": operator, "concept_key": f"{operator}:1"},
                state="committed",
            )
        )
        return row.id


def entries(api: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    response = api.get(ROUTE, headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()
    assert isinstance(data, list), data
    return data


def entry(api: TestClient, headers: dict[str, str], operator: str) -> dict[str, Any]:
    found = [e for e in entries(api, headers) if e["id"] == operator]
    assert len(found) == 1, f"one entry for {operator}"
    return found[0]


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
