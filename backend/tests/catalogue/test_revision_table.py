"""MKC-288: the history table of revised catalogue records (migration `0021`, additive).

Decision 48: `0021` adds `messkonzept_revision` and changes no table or column of `0020`;
its downgrade removes only that table. `test_single_migration_head` and
`test_revision_ids_are_unique` (`tests/db/test_migration_heads.py`) must still hold.
Pinned names: `tests/catalogue/revise.py`.
"""

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect

from tests.catalogue.conftest import ALEMBIC_INI
from tests.catalogue.revise import REVISION_COLUMNS
from tests.catalogue.test_commit_record import _schema


def test_migration_0021_follows_0020() -> None:
    script = ScriptDirectory.from_config(Config(str(ALEMBIC_INI)))
    revision = script.get_revision("0021")
    assert revision is not None
    assert revision.down_revision == "0020"


def test_the_revision_table_has_the_pinned_columns(engine: Engine) -> None:
    found = inspect(engine)
    assert found.has_table("messkonzept_revision")
    columns = {c["name"]: c for c in found.get_columns("messkonzept_revision")}
    assert set(columns) >= REVISION_COLUMNS, sorted(REVISION_COLUMNS - set(columns))
    for name in ("record_id", "body", "body_hash", "approved_by", "approved_at",
                 "committed_at", "revised_by", "revised_at"):  # fmt: skip
        assert columns[name]["nullable"] is False, name
    for name in ("item_id", "decision_id"):  # an imported record has neither
        assert columns[name]["nullable"] is True, name
    assert columns["revised_at"]["default"] is not None, "a server default (now())"
    keys = found.get_foreign_keys("messkonzept_revision")
    assert any(
        k["referred_table"] == "messkonzept" and k["constrained_columns"] == ["record_id"]
        for k in keys
    ), keys


def test_the_model_maps_the_revision_table() -> None:
    from mkc.db.models import MesskonzeptRevision

    assert MesskonzeptRevision.__tablename__ == "messkonzept_revision"
    assert set(MesskonzeptRevision.__table__.columns.keys()) >= REVISION_COLUMNS


def test_migration_0021_is_additive(engine: Engine) -> None:
    """`0021` adds only `messkonzept_revision`; the database is left at head."""
    config = Config(str(ALEMBIC_INI))
    try:
        command.downgrade(config, "0020")
        before = _schema(engine)
        command.upgrade(config, "0021")
        after = _schema(engine)
        assert "messkonzept_revision" in after and "messkonzept_revision" not in before
        assert {t: c for t, c in after.items() if t != "messkonzept_revision"} == before
        command.downgrade(config, "0020")
        assert _schema(engine) == before
    finally:
        command.upgrade(config, "head")
