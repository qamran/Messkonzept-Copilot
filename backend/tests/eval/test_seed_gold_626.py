"""MKC-626: `mkc eval seed-gold` fills the eval database with production's verified gold.

The eval database is a Postgres of its own in the cluster, so E6's runs and drafts never
reach the production review queue. Before a run it holds no gold; `mkc gold import` only
verifies items that exist, so it cannot fill an empty database. `seed-gold` reads the
source database's URL from an environment variable (never argv: the password stays out of
the process list) and copies the verified, not blind concept items into `DATABASE_URL`:
key, split, payload, drafter, verifier and draft prompt (facts and page refs only, the
second opinion is not copied). It writes nothing to the source. It is idempotent by key,
refuses a source equal to the target and a payload that is not facts only (nothing stored).
"""

import os
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner, Result

from mkc.cli import app
from mkc.db.models import GoldItem
from mkc.eval.runner import verified_gold
from tests.eval.bench import key
from tests.eval.conftest import ALEMBIC_INI
from tests.extraction.drafts import valid_draft

KEYS = [key("4.4"), key("5.1"), key("7.1")]
ENV = "MKC_GOLD_SOURCE_URL"


@pytest.fixture(scope="module")
def source_url(db_url: URL) -> Iterator[str]:
    """A second migrated database on the same server: production's stand-in."""
    name = f"mkc_test_src_{uuid.uuid4().hex[:12]}"
    admin = create_engine(db_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = db_url.set(database=name).render_as_string(hide_password=False)
    before = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    try:
        command.upgrade(Config(str(ALEMBIC_INI)), "head")
    finally:
        if before is None:
            del os.environ["DATABASE_URL"]
        else:
            os.environ["DATABASE_URL"] = before
    try:
        yield url
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def source(source_url: str) -> Iterator[sessionmaker[Session]]:
    engine = create_engine(source_url)
    with engine.begin() as conn:
        conn.execute(text("truncate gold_item restart identity cascade"))
    try:
        yield sessionmaker(engine)
    finally:
        engine.dispose()


@pytest.fixture
def bench(
    sessions: sessionmaker[Session],
    source: sessionmaker[Session],
    source_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Any]:
    split = tmp_path / "gold_split.yaml"
    split.write_text("pinned_dev: []\ndev:\n" + "".join(f"- {k}\n" for k in KEYS)
                     + "test: []\n", encoding="utf-8")  # fmt: skip
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(split))
    monkeypatch.setenv(ENV, source_url)
    with source() as session, session.begin():
        for k in KEYS[:2]:
            session.add(
                GoldItem(kind="concept", key=k, split="dev", payload=valid_draft(),
                         drafted_by="meta:muse-wonder-1.0", blind=False,
                         verified_by="user_test_admin", draft_prompt="gold_draft.v2",
                         second_payload=valid_draft(), second_drafted_by="gemini:g")
            )  # fmt: skip
        # not copied: unverified, blind, and a payload-less item
        session.add(GoldItem(kind="concept", key=KEYS[2], split="dev", payload=valid_draft(),
                             drafted_by="meta:m", blind=False))  # fmt: skip
        session.add(GoldItem(kind="concept", key=KEYS[0], split="dev", payload=valid_draft(),
                             blind=True, verified_by="user_test_admin"))  # fmt: skip
    return {"target": sessions, "source": source}


def seed(*extra: str) -> Result:
    return CliRunner().invoke(app, ["eval", "seed-gold", *extra])


def _rows(sessions: sessionmaker[Session]) -> list[GoldItem]:
    with sessions() as session:
        rows = list(session.scalars(select(GoldItem).order_by(GoldItem.key, GoldItem.blind)))
        session.expunge_all()
    return rows


def test_seed_copies_only_the_verified_drafted_gold(bench: dict[str, Any]) -> None:
    done = seed()
    assert done.exit_code == 0, done.output
    assert "2 verified gold items seeded" in done.output, done.output
    rows = _rows(bench["target"])
    assert [(r.key, r.blind) for r in rows] == [(KEYS[0], False), (KEYS[1], False)]
    first = rows[0]
    assert first.payload == valid_draft()
    assert (first.split, first.drafted_by, first.verified_by, first.draft_prompt) == (
        "dev", "meta:muse-wonder-1.0", "user_test_admin", "gold_draft.v2",
    )  # fmt: skip
    assert first.second_payload is None and first.second_drafted_by is None
    with bench["target"]() as session:
        assert sorted(verified_gold(session, "dev")) == sorted(KEYS[:2])


def test_seed_is_idempotent_and_takes_the_newer_payload(bench: dict[str, Any]) -> None:
    assert seed().exit_code == 0
    changed = valid_draft()
    changed["title"] = "Geändert"
    with bench["source"]() as session, session.begin():
        row = session.scalars(select(GoldItem).where(GoldItem.key == KEYS[0],
                                                     GoldItem.blind.is_(False))).one()  # fmt: skip
        row.payload = changed
    done = seed()
    assert done.exit_code == 0, done.output
    rows = _rows(bench["target"])
    assert len(rows) == 2
    assert rows[0].payload["title"] == "Geändert"


def test_seed_writes_nothing_to_the_source(bench: dict[str, Any]) -> None:
    before = [(r.key, r.blind, r.verified_by, r.payload) for r in _rows(bench["source"])]
    assert seed().exit_code == 0
    assert [(r.key, r.blind, r.verified_by, r.payload) for r in _rows(bench["source"])] == before


def test_seed_refuses_the_target_as_source(
    bench: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV, os.environ["DATABASE_URL"].replace("postgresql://", "postgres://"))
    done = seed()
    assert done.exit_code == 2, done.output
    assert "the source is the eval database itself" in done.output
    assert _rows(bench["target"]) == []


def test_seed_needs_the_source_variable(
    bench: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(ENV)
    done = seed()
    assert done.exit_code == 2, done.output
    assert ENV in done.output


def test_seed_takes_another_variable_name(
    bench: dict[str, Any], monkeypatch: pytest.MonkeyPatch, source_url: str
) -> None:
    monkeypatch.delenv(ENV)
    monkeypatch.setenv("OTHER_URL", source_url)
    done = seed("--source-env", "OTHER_URL")
    assert done.exit_code == 0, done.output


def test_seed_refuses_a_payload_that_is_not_facts_only(bench: dict[str, Any]) -> None:
    with bench["source"]() as session, session.begin():
        row = session.scalars(select(GoldItem).where(GoldItem.key == KEYS[1],
                                                     GoldItem.blind.is_(False))).one()  # fmt: skip
        row.payload = {**valid_draft(), "title": "x" * 5000}
    done = seed()
    assert done.exit_code == 2, done.output
    assert KEYS[1] in done.output
    with bench["target"]() as session:
        assert session.scalar(select(func.count()).select_from(GoldItem)) == 0
