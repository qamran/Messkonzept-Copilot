"""Fixtures for the MKC-30 tests: the migrated test database, emptied, with the catalogue.

The table `messkonzept` comes with migration `0017` (MKC-30), its history table
`messkonzept_revision` with `0021` (MKC-288). Until a table exists the fixture empties the
other tables only, so a test fails on the missing model or module, not here.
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
    " source_document, operator, blob"
)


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
