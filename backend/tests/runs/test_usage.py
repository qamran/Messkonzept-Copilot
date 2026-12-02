"""MKC-40 (feature 57, ruling 6): `GET /api/admin/usage`, the database and storage usage the
runs page shows next to the backup status, admin only.

- `database_bytes`: `pg_database_size` of the current database.
- `storage_bytes`: the stored blob bytes (the sum of `blob.size`).

A value that can't be read is null (the page shows "unknown"), never a made-up number. The
route sits under `/api/admin/` next to `/api/admin/backup-status`: it is about the
deployment, not about one run, and `/api/runs/usage` would collide with `/api/runs/{id}`.
"""

import hashlib

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Blob
from tests.runs.desk import USAGE, admin, client, member

MIB = 1024 * 1024


def add_blobs(sessions: sessionmaker[Session], *sizes: int) -> None:
    with sessions.begin() as session:
        for n, size in enumerate(sizes):
            data = bytes([n]) * size
            session.add(Blob(sha256=hashlib.sha256(data).hexdigest(), data=data, size=size))


def test_storage_is_the_stored_blob_bytes(sessions: sessionmaker[Session]) -> None:
    add_blobs(sessions, 100, 250)
    response = client().get(USAGE, headers=admin())
    assert response.status_code == 200, response.text
    assert response.json()["storage_bytes"] == 350


def test_no_blobs_is_zero_bytes_not_unknown(sessions: sessionmaker[Session]) -> None:
    response = client().get(USAGE, headers=admin())
    assert response.status_code == 200, response.text
    assert response.json()["storage_bytes"] == 0


def test_database_is_the_current_database_size(sessions: sessionmaker[Session]) -> None:
    response = client().get(USAGE, headers=admin())
    assert response.status_code == 200, response.text
    with sessions() as session:
        size = session.scalar(text("select pg_database_size(current_database())"))
    reported = response.json()["database_bytes"]
    assert isinstance(reported, int) and reported > 0
    assert abs(reported - int(size)) < MIB  # the same database, give or take a page write


def test_usage_is_admin_only(sessions: sessionmaker[Session]) -> None:
    api = client()
    assert api.get(USAGE, headers=admin()).status_code == 200  # the anchor
    assert api.get(USAGE).status_code == 401
    assert api.get(USAGE, headers=member()).status_code == 403
