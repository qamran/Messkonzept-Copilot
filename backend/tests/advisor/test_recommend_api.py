"""MKC-38: `POST /api/advisor/recommend` over the database (design section 7, feature 55).

Pinned HTTP interface:

- `POST /api/advisor/recommend` (any signed-in user), body a bare `SiteFacts` (as
  `POST /api/advisor/questions` takes; the operator is `operator_id`), returns a
  `Recommendation` (`mkc.advisor.explain`, see `test_explain.py`) built by `recommend_site`
  over the stored rule table and the operator's approved catalogue (`messkonzept`).
- Every returned recommendation has passed `check_citations` against that catalogue: a
  citation names the record's `document_hash` column and its `body.source.page`. The check
  runs inside `recommend_site` (after `recommend`, read from the module, so a test can replace
  it); a `CitationError` is answered with 500 and the detail `CITATION_DETAIL`, never with
  the recommendation.
- The route builds no model client of its own: it takes `get_model_client` (or none at all);
  the fixture makes `ModelClient.from_settings` and `DecisionClient.from_settings` raise.
- No token: 401. A body that is not `SiteFacts`: 422. No 5xx when no model is configured:
  the route answers without a model, or through `get_model_client` (replaced here by a fake).
"""

import importlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from mkc.advisor.api import get_model_client
from mkc.advisor.rules import sync_rules
from mkc.api.app import create_app
from mkc.config import Settings
from mkc.db.models import Messkonzept
from mkc.decision.client import DecisionClient
from mkc.harness.drafts import body_hash
from mkc.models.client import ModelClient
from tests.advisor.scenarios import (
    C3,
    CATALOGUE,
    ERZEUGUNG_GEMESSEN,
    OPERATOR,
    RULES,
    facts,
    pv,
)
from tests.advisor.test_rules_api import ISSUER, KEY, ORIGIN, user
from tests.models.fakes import ai, fake
from tests.models.test_client import Built, config

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
RECOMMEND = "/api/advisor/recommend"
HASH = "e" * 64
"""The records' `document_hash` column; the bodies' `source.document` is `"d" * 64`."""
AT = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
CITATION_DETAIL = "The recommendation failed its citation check"


def _no_client(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("the route built its own client; it must use get_model_client")


@pytest.fixture
def api(database_env: URL, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The app over the test database: the synthetic catalogue (column hash `HASH`) and the
    scenario rules (all but the human-verified one); the model client is a harmless fake."""
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        conn.execute(text("truncate messkonzept, advisor_rule restart identity cascade"))
    with sessionmaker(eng).begin() as session:
        for concept in CATALOGUE:
            body = concept.body.model_dump(mode="json")
            session.add(
                Messkonzept(
                    document_hash=HASH,
                    concept_key=concept.concept_key,
                    body=body,
                    body_hash=body_hash(body),
                    approved_by="user_fixture",
                    approved_at=AT,
                )
            )
        # A sync never stores a human-verified row; the heat-pump rule plays no part here.
        sync_rules(session, [r for r in RULES if r.status != "human_verified"])
    eng.dispose()
    monkeypatch.setattr(ModelClient, "from_settings", _no_client)
    monkeypatch.setattr(DecisionClient, "from_settings", _no_client)
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    app = create_app(settings, key_resolver=lambda _t: KEY.public_key())
    model_client = ModelClient(config(), Built(fake(ai("A short summary."))))
    app.dependency_overrides[get_model_client] = lambda: model_client
    yield TestClient(app)
    app.dependency_overrides.clear()


def post(api: TestClient, body: dict[str, Any], headers: dict[str, str] | None = None) -> Any:
    return api.post(RECOMMEND, json=body, headers=user() if headers is None else headers)


def test_recommend_returns_the_match_with_checked_citations(api: TestClient) -> None:
    # MKC-317: one plant is stated, so no nested several-plants question is left open.
    site = facts(pv=pv(generation_metered=True) | {"several_plants": False})
    response = post(api, site.model_dump(mode="json"))

    assert response.status_code == 200
    rec = response.json()
    assert rec["operator_id"] == OPERATOR
    assert rec["status"] == "match"
    [shown] = rec["concepts"]
    assert (shown["record_key"], shown["number"], shown["title"]) == (
        f"{OPERATOR}:3",
        "3",
        C3.body.title,
    )
    # MKC-365.2, decision 329: each mark carries the record's printed condition (none here).
    assert shown["lbs"] == [
        {"code": ERZEUGUNG_GEMESSEN, "provenance": "inferred", "condition": None}
    ]
    assert "inferred" in rec["explanation"].lower()
    [citation] = rec["citations"]
    assert citation["record_key"] == f"{OPERATOR}:3"
    assert citation["number"] == "3"
    assert citation["document"] == HASH
    assert citation["page"] == C3.body.source.page
    assert isinstance(citation["concept_id"], int)
    assert rec["questions"] == []


def test_recommend_lists_questions_for_an_ambiguous_site(api: TestClient) -> None:
    response = post(api, facts(pv=pv()).model_dump(mode="json"))

    assert response.status_code == 200
    rec = response.json()
    assert rec["status"] == "ambiguous"
    assert [c["number"] for c in rec["concepts"]] == ["2", "8"]
    assert [c["record_key"] for c in rec["citations"]] == [f"{OPERATOR}:2", f"{OPERATOR}:8"]
    ambiguous = [q for q in rec["questions"] if q["kind"] == "ambiguous"]
    assert [q["record_keys"] for q in ambiguous] == [[f"{OPERATOR}:2", f"{OPERATOR}:8"]]
    assert {"kind", "text", "record_keys", "field"} <= set(ambiguous[0])


def test_recommend_without_a_match_shows_nothing_to_cite(api: TestClient) -> None:
    separate = facts(pv=pv(), battery={"present": True, "inverter": "separate"})
    response = post(api, separate.model_dump(mode="json"))

    assert response.status_code == 200
    rec = response.json()
    assert (rec["status"], rec["concepts"], rec["citations"]) == ("none", [], [])
    assert [q["kind"] for q in rec["questions"]] == ["no_match"]


def test_a_citation_that_fails_the_check_is_never_returned(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    explain = importlib.import_module("mkc.advisor.explain")
    real = explain.recommend

    def tampered(*args: Any, **kwargs: Any) -> Any:
        rec = real(*args, **kwargs)
        bad = [c.model_copy(update={"page": c.page + 1}) for c in rec.citations]
        return rec.model_copy(update={"citations": bad})

    monkeypatch.setattr(explain, "recommend", tampered)
    response = post(api, facts(pv=pv(generation_metered=True)).model_dump(mode="json"))

    assert response.status_code == 500
    assert response.json() == {"detail": CITATION_DETAIL}


def test_recommend_needs_a_signed_in_user(api: TestClient) -> None:
    response = api.post(RECOMMEND, json=facts().model_dump(mode="json"))

    assert response.status_code == 401


def test_recommend_refuses_a_body_that_is_not_site_facts(api: TestClient) -> None:
    assert post(api, {"facts": {"operator_id": OPERATOR}, "extra": 1}).status_code == 422
    assert post(api, {"operator_id": ""}).status_code == 422


# --- MKC-315: conditional candidates ---------------------------------------------------------


def test_recommend_returns_conditional_candidates_for_an_open_fact(api: TestClient) -> None:
    """MKC-315: an open generation meter gives the conditional shape, with checked citations
    (see `test_explain_conditional.py`): R_PV (C2, C8) needs "no", R_PV_METERED (C3) "yes"."""
    site = facts(pv=pv(generation_metered=None), unknown=["pv.generation_metered"])
    response = post(api, site.model_dump(mode="json"))

    assert response.status_code == 200
    rec = response.json()
    assert (rec["status"], rec["concepts"]) == ("conditional", [])
    assert [c["number"] for c in rec["conditional"]] == ["2", "8", "3"]
    assert [c["depends_on"] for c in rec["conditional"]] == [
        [{"field": "pv.generation_metered", "value": "no"}],
        [{"field": "pv.generation_metered", "value": "no"}],
        [{"field": "pv.generation_metered", "value": "yes"}],
    ]
    assert {"concept_id", "record_key", "number", "title", "lbs"} <= set(rec["conditional"][0])
    assert [(c["record_key"], c["document"]) for c in rec["citations"]] == [
        (f"{OPERATOR}:2", HASH),
        (f"{OPERATOR}:8", HASH),
        (f"{OPERATOR}:3", HASH),
    ]
    [meter] = [q for q in rec["questions"] if q["field"] == "pv.generation_metered"]
    assert meter["kind"] == "unknown_fact"
    assert meter["answers"] == [
        {"answer": "yes", "record_keys": [f"{OPERATOR}:3"]},
        {"answer": "no", "record_keys": [f"{OPERATOR}:2", f"{OPERATOR}:8"]},
    ]
    assert "no_match" not in [q["kind"] for q in rec["questions"]]
