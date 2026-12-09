"""Helpers for the review-queue tests (MKC-29): a migrated, emptied test database, signed
Clerk tokens, the API with its seams replaced, and pending drafts on the synthetic catalogue.

Every guessed name lives here or in `desk.py`, so a coordinator ruling changes one place
(assumptions in `handoff/lane-a.md`, section "Red tests (MKC-29)"):

- the router module `mkc.api.review`, included by `create_app`;
- its FastAPI dependencies `get_blob_store` (the document store the region and
  `validate_draft` read the PDF from) and `get_decision_client` (MKC-47's `DecisionClient`,
  or None); the tests replace both through `app.dependency_overrides`;
- the database is the one in DATABASE_URL (`mkc.db.session.get_engine`), as for the worker.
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


@pytest.fixture
def engine(database_env: URL) -> Iterator[Engine]:
    """The test database at head, with every table these tests write emptied."""
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        conn.execute(
            text(
                "truncate run_log, turn, approval, draft, item, run, tool_cache, gold_item,"
                " decision_check,"
                " source_document, operator, blob restart identity cascade"
            )
        )
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def sessions(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine)
