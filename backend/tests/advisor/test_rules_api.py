"""MKC-37 (new ruling 1 (d)): the rule table's admin API, behind the review page.

Pinned HTTP interface:

- `GET /api/advisor/rules` (admin): every rule row as JSON, ordered by id: `id`, `title`,
  `when`, `lbs`, `concept`, `status`, `provenance` (`sources`, `drafted_by`, `checked_by`,
  `citation` {`document`, `page`, `quote`} or null), `verified_by`, `verified_at` (ISO 8601
  or null), `edited`. The page shows only the `needs_review` rows.
- `POST /api/advisor/rules/{rule_id}` (admin), body a `RuleBody` (`title`, `when`, `lbs`,
  `concept`; any other field is a 422): only for a `needs_review` row (409 otherwise);
  stores the corrected row as `human_verified` by the signed-in admin (the token's `sub`) now;
  returns the row. 404 for an unknown id; 422 for an LBS code outside the Codeliste or a
  rule without a condition.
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
from tests.advisor.scenarios import DRAFTER, R_BEZUG, R_PV, rule

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
ISSUER = "https://example-instance.clerk.accounts.dev"
ORIGIN = "http://localhost:5173"
ADMIN_ID = "user_admin_1"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
RULES = "/api/advisor/rules"

PENDING = rule(
    "pv-speicher-getrennt",
    {"pv": True, "battery": True, "battery_inverter": "separate"},
    R_PV.lbs,
    {"components": ["G", "B"]},
    status="needs_review",
)
REVIEW = f"{RULES}/pv-speicher-getrennt"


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
    return {"Authorization": f"Bearer {_token('', 'user_2')}"}


@pytest.fixture
def api(database_env: URL) -> Iterator[TestClient]:
    """The app over the test database; the rule table holds a derived, a machine-verified and
    a `needs_review` row."""
    from mkc.advisor.rules import sync_rules

    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        if conn.execute(text("select to_regclass('advisor_rule')")).scalar() is not None:
            conn.execute(text("truncate advisor_rule"))
    machine = rule("pv-ueberschuss", R_PV.when.model_dump(), R_PV.lbs, status="machine_verified")
    with sessionmaker(eng).begin() as session:
        sync_rules(session, [R_BEZUG, machine, PENDING])
    eng.dispose()
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    app = create_app(settings, key_resolver=lambda _t: KEY.public_key())
    yield TestClient(app)


def body(**changes: Any) -> dict[str, Any]:
    raw = PENDING.model_dump(mode="json", include={"title", "when", "lbs", "concept"})
    return raw | changes


def stored(api: TestClient, rule_id: str = "pv-speicher-getrennt") -> dict[str, Any]:
    return {r["id"]: r for r in api.get(RULES, headers=admin()).json()}[rule_id]


def test_list_rules_with_status_and_provenance(api: TestClient) -> None:
    response = api.get(RULES, headers=admin())

    assert response.status_code == 200
    rows = response.json()
    assert [(r["id"], r["status"]) for r in rows] == [
        ("bezug", "derived"),
        ("pv-speicher-getrennt", "needs_review"),
        ("pv-ueberschuss", "machine_verified"),
    ]
    pending = rows[1]
    assert pending["provenance"]["drafted_by"] == DRAFTER
    assert pending["provenance"]["citation"] == {
        "document": "d" * 64,
        "page": 3,
        "quote": "nur mit Speicher",
    }
    assert pending["provenance"]["sources"] == ["synthetic fixture pv-speicher-getrennt"]
    assert pending["verified_by"] is None
    assert pending["verified_at"] is None
    assert pending["edited"] is False
    assert pending["when"]["battery_inverter"] == "separate"


def test_verify_marks_the_admin_and_the_time(api: TestClient) -> None:
    before = datetime.now(UTC)

    response = api.post(REVIEW, json=body(), headers=admin())

    assert response.status_code == 200
    row = response.json()
    assert row["status"] == "human_verified"
    assert row["verified_by"] == ADMIN_ID
    at = datetime.fromisoformat(row["verified_at"])
    assert before - timedelta(seconds=5) <= at <= datetime.now(UTC) + timedelta(seconds=5)
    assert row["edited"] is False
    assert stored(api)["status"] == "human_verified"


def test_edit_keeps_provenance(api: TestClient) -> None:
    when = PENDING.when.model_dump() | {"battery_inverter": "shared"}
    response = api.post(REVIEW, json=body(title="Corrected", when=when), headers=admin())

    assert response.status_code == 200
    row = response.json()
    assert row["edited"] is True
    assert row["title"] == "Corrected"
    assert row["when"]["battery_inverter"] == "shared"
    assert row["provenance"] == PENDING.model_dump(mode="json")["provenance"]
    assert row["id"] == "pv-speicher-getrennt"


@pytest.mark.parametrize("rule_id", ["bezug", "pv-ueberschuss"])
def test_only_needs_review_rows_are_reviewed(api: TestClient, rule_id: str) -> None:
    response = api.post(f"{RULES}/{rule_id}", json=body(), headers=admin())

    assert response.status_code == 409
    assert stored(api, rule_id)["verified_by"] is None


@pytest.mark.parametrize(
    "extra",
    [
        pytest.param({"status": "human_verified"}, id="status"),
        pytest.param({"verified_by": "someone_else"}, id="verifier"),
        pytest.param({"verified_at": "2026-01-01T00:00:00Z"}, id="time"),
        pytest.param({"provenance": {"sources": ["x"]}}, id="provenance"),
        pytest.param({"edited": False}, id="edited"),
    ],
)
def test_body_cannot_set_status_verifier_or_provenance(
    api: TestClient, extra: dict[str, Any]
) -> None:
    response = api.post(REVIEW, json=body() | extra, headers=admin())

    assert response.status_code == 422
    assert stored(api)["status"] == "needs_review"


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"lbs": ["9992000000999"]}, id="lbs-not-in-codeliste"),
        pytest.param({"when": {}}, id="no-condition"),
        pytest.param({"lbs": []}, id="no-lbs"),
    ],
)
def test_invalid_body_is_422(api: TestClient, changes: dict[str, Any]) -> None:
    response = api.post(REVIEW, json=body(**changes), headers=admin())

    assert response.status_code == 422


def test_unknown_rule_is_404(api: TestClient) -> None:
    response = api.post(f"{RULES}/no-such-rule", json=body(), headers=admin())

    assert response.status_code == 404


@pytest.mark.parametrize(("method", "path"), [("get", RULES), ("post", REVIEW)])
def test_rule_routes_need_an_admin(api: TestClient, method: str, path: str) -> None:
    kwargs: dict[str, Any] = {"json": body()} if method == "post" else {}

    anonymous = getattr(api, method)(path, **kwargs)
    signed_in = getattr(api, method)(path, headers=user(), **kwargs)

    assert anonymous.status_code == 401
    assert signed_in.status_code == 403
    assert stored(api)["status"] == "needs_review"


def test_lbs_options_for_the_form(api: TestClient) -> None:
    response = api.get("/api/advisor/lbs", headers=user())

    assert response.status_code == 200
    assert response.json() == [{"code": s.code, "bezeichnung": s.bezeichnung} for s in load_lbs()]
    assert api.get("/api/advisor/lbs").status_code == 401
