"""MKC-595.14 (issue #609), scope 1: the settings store's table comes from a migration on the
single head.

Pinned (test agent): migration `0022` (`down_revision = "0021"`; the coordinator may
re-chain the number) creates table `model_setting`: one append-only row per stored version
(kind role or prompt, the role or prompt id, the value as JSON, reason, who, when, whether it
is a reset). These tests name the table, not the revision number, so a re-chain keeps them.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from tests.db.test_migration_heads import MIGRATIONS, _revision, migration_heads
from tests.models_admin.helpers import ALEMBIC_INI, TABLE


def _head_file() -> Path:
    (head,) = migration_heads(MIGRATIONS)
    return next(
        p for p in (MIGRATIONS / "versions").glob("*.py") if _revision(p, "revision") == head
    )


def test_the_head_migration_creates_the_store_table() -> None:
    source = _head_file().read_text(encoding="utf-8")
    assert f'"{TABLE}"' in source
    assert "create_table" in source


def test_upgrade_to_head_creates_the_table_and_downgrade_drops_it(database_env: URL) -> None:
    config = Config(str(ALEMBIC_INI))
    command.upgrade(config, "head")
    engine = create_engine(database_env)
    try:
        with engine.connect() as conn:
            assert conn.execute(text(f"select to_regclass('{TABLE}')")).scalar() is not None
        command.downgrade(config, "-1")
        with engine.connect() as conn:
            assert conn.execute(text(f"select to_regclass('{TABLE}')")).scalar() is None
    finally:
        command.upgrade(config, "head")
        engine.dispose()
