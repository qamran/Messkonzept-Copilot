"""Fixtures for the MKC-40 tests (runs page and trace view): the migrated test database,
emptied, so "newest first" and the blob byte sum see only the rows a test writes."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"

TABLES = (
    "run_log, turn, review_decision, approval, draft, item, run, tool_cache, gold_item,"
    " source_document, operator, blob, messkonzept"
)


@pytest.fixture
def engine(database_env: URL) -> Iterator[Engine]:
    """The test database at head, with every table these tests read emptied."""
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        conn.execute(text(f"truncate {TABLES} restart identity cascade"))
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def sessions(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine)


@pytest.fixture
def no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ruling 3: the API process never calls a model and never runs a run itself. Any model
    client or executor built in this process fails the test."""

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the API built a model client or an executor")

    monkeypatch.setattr("mkc.cli.make_client", refuse)
    monkeypatch.setattr("mkc.cli.build_executor", refuse)
    monkeypatch.setattr("mkc.worker.main.build_executor", refuse)
    monkeypatch.setattr("mkc.models.client.ModelClient.from_settings", refuse)
