"""Fixtures for the MKC-31 tests: the migrated test database, emptied.

Only the DB tests (`test_eval_cli.py`) use them; the metric, scorer, E2, E9 and report
tests are pure and need no database. No test reads the local lane database (`mkc_lane_a`):
every row is synthetic and written here.
"""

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
    """The test database at head, with every table these tests write emptied."""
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
