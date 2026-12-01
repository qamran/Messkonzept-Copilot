"""MKC-37 (ruling 1): the rule table's admin API, behind the verification page.

Pinned HTTP interface:

- `GET /api/advisor/rules` (admin): every rule row as JSON, ordered by id: `id`, `title`,
  `when`, `lbs`, `concept`, `provenance` (`drafted_by`, `sources`), `verified_by`,
  `verified_at` (ISO 8601 or null), `edited`.
- `POST /api/advisor/rules/{rule_id}` (admin), body a `RuleBody` (`title`, `when`, `lbs`,
  `concept`; any other field is a 422): stores the corrected row and marks it verified by the
  signed-in admin (the token's `sub`) now; returns the row. 404 for an unknown id; 422 for an
  LBS code outside the Codeliste or a rule without a condition.
- `GET /api/advisor/lbs` (any signed-in user): the Codeliste structures for the form's
  checkboxes, `[{code, bezeichnung}]` in file order.
- No token: 401; a signed-in user without the admin role: 403 on the rule routes.
"""

import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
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
from sqlalchemy.orm import sessionmaker

from mkc.api.app import create_app
from mkc.config import Settings
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import R_BEZUG, R_PV

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
ISSUER = "https://example-instance.clerk.accounts.dev"
ORIGIN = "http://localhost:5173"
ADMIN_ID = "user_admin_1"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
RULES = "/api/advisor/rules"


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


ADMIN = {"Authorization": f"Bearer {_token('admin', ADMIN_ID)}"}
USER = {"Authorization": f"Bearer {_token('', 'user_2')}"}


@pytest.fixture
def api(database_env: URL) -> Iterator[TestClient]:
    """The app over the test database, with the rule table holding two drafted rows."""
    from mkc.advisor.rules import sync_rules

    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        if conn.execute(text("select to_regclass('advisor_rule')")).scalar() is not None:
            conn.execute(text("truncate advisor_rule"))
    drafted = [
        r.model_copy(update={"verified_by": None, "verified_at": None}) for r in (R_PV, R_BEZUG)
    ]
    with sessionmaker(eng).begin() as session:
        sync_rules(session, drafted)
    eng.dispose()
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    app = create_app(settings, key_resolver=lambda _t: KEY.public_key())
    yield TestClient(app)


def body(**changes: Any) -> dict[str, Any]:
    raw = R_PV.model_dump(mode="json", include={"title", "when", "lbs", "concept"})
    return raw | changes


def test_list_rules_with_provenance(api: TestClient) -> None:
    response = api.get(RULES, headers=ADMIN)

    assert response.status_code == 200
    rows = response.json()
    assert [r["id"] for r in rows] == ["bezug", "pv-ueberschuss"]
    pv = rows[1]
    assert pv["provenance"] == {"drafted_by": "fixture", "sources": ["synthetic test fixture"]}
    assert pv["verified_by"] is None
    assert pv["verified_at"] is None
    assert pv["edited"] is False
    assert pv["lbs"] == R_PV.lbs
    assert pv["when"]["feed_in"] == "surplus"


def test_verify_marks_the_admin_and_the_time(api: TestClient) -> None:
    before = datetime.now(UTC)

    response = api.post(f"{RULES}/pv-ueberschuss", json=body(), headers=ADMIN)

    assert response.status_code == 200
    row = response.json()
    assert row["verified_by"] == ADMIN_ID
    at = datetime.fromisoformat(row["verified_at"])
    assert before - timedelta(seconds=5) <= at <= datetime.now(UTC) + timedelta(seconds=5)
    assert row["edited"] is False
    listed = {r["id"]: r for r in api.get(RULES, headers=ADMIN).json()}
    assert listed["pv-ueberschuss"]["verified_by"] == ADMIN_ID
    assert listed["bezug"]["verified_by"] is None


def test_edit_keeps_provenance(api: TestClient) -> None:
    response = api.post(
        f"{RULES}/pv-ueberschuss",
        json=body(title="PV surplus, corrected", when=R_PV.when.model_dump() | {"battery": None}),
        headers=ADMIN,
    )

    assert response.status_code == 200
    row = response.json()
    assert row["edited"] is True
    assert row["title"] == "PV surplus, corrected"
    assert row["when"]["battery"] is None
    assert row["provenance"] == {"drafted_by": "fixture", "sources": ["synthetic test fixture"]}
    assert row["id"] == "pv-ueberschuss"


@pytest.mark.parametrize(
    "extra",
    [
        pytest.param({"verified_by": "someone_else"}, id="verifier"),
        pytest.param({"verified_at": "2026-01-01T00:00:00Z"}, id="time"),
        pytest.param({"provenance": {"drafted_by": "me", "sources": ["x"]}}, id="provenance"),
        pytest.param({"edited": False}, id="edited"),
    ],
)
def test_body_cannot_set_verifier_or_provenance(api: TestClient, extra: dict[str, Any]) -> None:
    response = api.post(f"{RULES}/pv-ueberschuss", json=body() | extra, headers=ADMIN)

    assert response.status_code == 422
    row = {r["id"]: r for r in api.get(RULES, headers=ADMIN).json()}["pv-ueberschuss"]
    assert row["verified_by"] is None


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"lbs": ["9992000000999"]}, id="lbs-not-in-codeliste"),
        pytest.param({"when": {}}, id="no-condition"),
        pytest.param({"lbs": []}, id="no-lbs"),
    ],
)
def test_invalid_body_is_422(api: TestClient, changes: dict[str, Any]) -> None:
    response = api.post(f"{RULES}/pv-ueberschuss", json=body(**changes), headers=ADMIN)

    assert response.status_code == 422


def test_unknown_rule_is_404(api: TestClient) -> None:
    response = api.post(f"{RULES}/no-such-rule", json=body(), headers=ADMIN)

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("method", "path"),
    [("get", RULES), ("post", f"{RULES}/pv-ueberschuss")],
)
def test_rule_routes_need_an_admin(api: TestClient, method: str, path: str) -> None:
    kwargs: dict[str, Any] = {"json": body()} if method == "post" else {}

    anonymous = getattr(api, method)(path, **kwargs)
    user = getattr(api, method)(path, headers=USER, **kwargs)

    assert anonymous.status_code == 401
    assert user.status_code == 403
    row = {r["id"]: r for r in api.get(RULES, headers=ADMIN).json()}["pv-ueberschuss"]
    assert row["verified_by"] is None


def test_lbs_options_for_the_form(api: TestClient) -> None:
    response = api.get("/api/advisor/lbs", headers=USER)

    assert response.status_code == 200
    assert response.json() == [{"code": s.code, "bezeichnung": s.bezeichnung} for s in load_lbs()]
    assert api.get("/api/advisor/lbs").status_code == 401
