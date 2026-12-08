"""MKC-595.14 (issue #609): shared helpers of the "Models and prompts" tests.

A plain module, not a `conftest.py` (a conftest selects the full suite, decision 279): the
test modules import the fixture `api` and the token helpers by name.

The pinned interfaces are in the docstring of each test module; the store is
`mkc.models.settings` and its table `model_setting` (migration `0022`).
"""

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from mkc.api.app import create_app
from mkc.config import Settings

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
ISSUER = "https://example-instance.clerk.accounts.dev"
ORIGIN = "http://localhost:5173"
ADMIN_ID = "user_admin_models"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)

BASE = "/api/admin/models"
TABLE = "model_setting"


def _token(role: str | None, sub: str) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": sub,
        "iss": ISSUER,
        "azp": ORIGIN,
        "iat": now,
        "nbf": now - 5,
        "exp": now + 60,
    }
    if role is not None:
        claims["role"] = role
    return jwt.encode(claims, KEY, algorithm="RS256")


def admin() -> dict[str, str]:
    """Fresh per request: a token minted at import could expire within a long run."""
    return {"Authorization": f"Bearer {_token('admin', ADMIN_ID)}"}


def user() -> dict[str, str]:
    return {"Authorization": f"Bearer {_token('', 'user_plain')}"}


def empty(url: URL) -> None:
    """Empty the store's table (if it exists) and `run_log`: the database lives for the whole
    test session, so no override or spend row may reach a later test."""
    engine = create_engine(url)
    with engine.begin() as conn:
        if conn.execute(text(f"select to_regclass('{TABLE}')")).scalar() is not None:
            conn.execute(text(f"truncate {TABLE} restart identity"))
        conn.execute(text("truncate run_log"))
    engine.dispose()


def migrate(url: URL) -> None:
    """Upgrade the test database to head and empty the store's table and `run_log`."""
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    empty(url)


@pytest.fixture
def api(database_env: URL) -> Iterator[TestClient]:
    """The app over the test database, the store empty: every role on its file default.
    Emptied again afterwards."""
    migrate(database_env)
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    app = create_app(settings, key_resolver=lambda _t: KEY.public_key())
    try:
        yield TestClient(app)
    finally:
        empty(database_env)


def rows(url: URL) -> list[tuple[Any, ...]]:
    """Every row of the store's table, by id: what "stores nothing" and "append-only" read."""
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return [tuple(r) for r in conn.execute(text(f"select * from {TABLE} order by id"))]
    finally:
        engine.dispose()


def view(api: TestClient) -> dict[str, Any]:
    response = api.get(BASE, headers=admin())
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


def role_entry(api: TestClient, role: str) -> dict[str, Any]:
    return next(r for r in view(api)["roles"] if r["role"] == role)


def prompt_entry(api: TestClient, prompt_id: str) -> dict[str, Any]:
    return next(p for p in view(api)["prompts"] if p["id"] == prompt_id)


def editable_part(prompt: dict[str, Any]) -> dict[str, Any]:
    return next(p for p in prompt["parts"] if p["editable"])


def fixed_parts(prompt: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for p in prompt["parts"] if not p["editable"]]
