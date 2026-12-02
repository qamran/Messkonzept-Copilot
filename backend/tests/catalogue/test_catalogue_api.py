"""MKC-41 (feature 59): `GET /api/catalogue`, the approved records per operator.

Pinned HTTP interface (the test agent's red tests; fixtures in `shelf.py`):

- `GET /api/catalogue`, any signed-in user (no admin role needed: `/api/advisor/recommend`
  reads the same table for any signed-in user, and MKC-43 makes this view public). No
  token: 401. Read-only: POST, PUT, PATCH and DELETE answer 405.
- Response: `{"operators": [{"operator_id", "concepts": [concept, ...]}, ...]}`, operators
  sorted by id. The operator is the record body's `operator` (as `load_concepts` reads it).
  Each concept: `record_id` (the `messkonzept.id`), `concept_key`, `number`, `title`,
  `document` (the record's `document_hash` column, as the advisor's citations), `page`
  (the body's `source.page`) and `lbs`: `[{"code", "provenance", "condition"}]` as stored.
  The order of concepts inside an operator is not pinned.
- Only committed records (`messkonzept` rows): a saved draft or a pending approval never
  appears (coordinator ruling 1). The approver's Clerk id (`approved_by`) is not sent.
- No model call at all (ruling 6): building any model, decision or embedding client fails.
- Not pinned (open point): whether an operator with no records is listed with an empty list.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.decision.client import DecisionClient
from mkc.models.client import EmbeddingClient, ModelClient
from tests.advisor.test_rules_api import user
from tests.catalogue import shelf
from tests.catalogue.shelf import (
    B1,
    B11,
    B44,
    BERLIN,
    CATALOGUE,
    CODE_PENDING,
    COMPARISON,
    CONDITION,
    DATASET_A,
    HASH,
    S1,
    S35,
    SACHSEN,
    Rec,
    seed,
)
from tests.review.desk import Desk


@pytest.fixture
def api(engine: Engine) -> TestClient:
    return shelf.client()


def get(api: TestClient, path: str = CATALOGUE) -> Any:
    response = api.get(path, headers=user())
    assert response.status_code == 200, response.text
    return response.json()


def concepts_of(body: Any, operator: str) -> list[dict[str, Any]]:
    [entry] = [o for o in body["operators"] if o["operator_id"] == operator]
    return list(entry["concepts"])


def by_number(concepts: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {c["number"]: c for c in concepts}


# --- access -------------------------------------------------------------------------------


@pytest.mark.parametrize("path", [CATALOGUE, COMPARISON])
def test_the_catalogue_routes_need_a_signed_in_user(api: TestClient, path: str) -> None:
    assert api.get(path).status_code == 401


@pytest.mark.parametrize("path", [CATALOGUE, COMPARISON])
def test_any_signed_in_user_may_read_the_catalogue(
    api: TestClient, sessions: sessionmaker[Session], path: str
) -> None:
    seed(sessions, DATASET_A)
    assert api.get(path, headers=user()).status_code == 200  # no admin role in `user()`


@pytest.mark.parametrize("path", [CATALOGUE, COMPARISON])
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_the_catalogue_routes_are_read_only(api: TestClient, path: str, method: str) -> None:
    assert api.get(path, headers=user()).status_code == 200  # the route exists
    assert api.request(method.upper(), path, headers=user(), json={}).status_code == 405


# --- the records per operator -------------------------------------------------------------


def test_the_catalogue_lists_the_committed_records_per_operator(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    ids = dict(zip(DATASET_A, seed(sessions, DATASET_A), strict=True))

    body = get(api)

    operators = [o["operator_id"] for o in body["operators"]]
    assert operators == sorted(operators)
    assert {BERLIN, SACHSEN} <= set(operators)
    berlin = by_number(concepts_of(body, BERLIN))
    sachsen = by_number(concepts_of(body, SACHSEN))
    assert set(berlin) == {"4.4", "1.1", "2.1", "1"}
    assert set(sachsen) == {"3-5", "1"}  # the two "1"s stay apart: one per operator
    for rec, numbers in ((B44, berlin), (S35, sachsen), (B11, berlin), (S1, sachsen)):
        shown = numbers[rec.number]
        assert shown["record_id"] == ids[rec]
        assert shown["concept_key"] == rec.concept_key
        assert shown["title"] == rec.title
        assert shown["document"] == HASH[rec.operator]  # the column, not `source.document`
        assert shown["page"] == rec.page
    assert berlin["1.1"]["lbs"] == [
        {"code": B11.lbs[0][0], "provenance": "stated", "condition": None},
        {"code": B11.lbs[1][0], "provenance": "stated", "condition": CONDITION},
    ]
    assert sachsen["3-5"]["lbs"] == [{"code": S35.lbs[0][0], "provenance": "inferred",
                                      "condition": None}]  # fmt: skip
    assert sachsen["1"]["lbs"] == []
    assert "approved_by" not in str(body) and "user_synthetic_approver" not in str(body)


def test_one_operator_alone_is_listed_cleanly(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    """Today only Berlin has records (ruling 5)."""
    seed(sessions, [B44, B1])

    body = get(api)

    assert set(by_number(concepts_of(body, BERLIN))) == {"4.4", "1"}
    for entry in body["operators"]:
        if entry["operator_id"] != BERLIN:
            assert entry["concepts"] == []


def test_an_empty_catalogue_lists_no_concept(api: TestClient) -> None:
    body = get(api)
    assert all(entry["concepts"] == [] for entry in body["operators"])
    comparison = get(api, COMPARISON)
    assert comparison["rows"] == [] and comparison["no_lbs"] == []


# --- ruling 1: drafts and pending approvals never appear ----------------------------------


def test_a_draft_waiting_for_approval_never_appears(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, [B44])
    desk = Desk(sessions, operator_id=BERLIN)
    pending = Rec(BERLIN, "9.9", "Synthetic draft still pending", 7,
                  ((CODE_PENDING, "stated", None),))  # fmt: skip
    desk.pending(pending.title, concept_key=pending.concept_key, body=pending.body())

    catalogue = get(api)
    comparison = get(api, COMPARISON)

    assert set(by_number(concepts_of(catalogue, BERLIN))) == {"4.4"}
    for body in (catalogue, comparison):
        assert pending.title not in str(body)
        assert CODE_PENDING not in str(body)
    assert CODE_PENDING not in [row["code"] for row in comparison["rows"]]


# --- ruling 6: no model call ----------------------------------------------------------------


def test_the_catalogue_routes_build_no_model_client(
    api: TestClient, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("the catalogue built a model client")

    for cls in (ModelClient, DecisionClient, EmbeddingClient):
        monkeypatch.setattr(cls, "__init__", refuse)
        monkeypatch.setattr(cls, "from_settings", refuse, raising=False)
    seed(sessions, DATASET_A)

    assert len(get(api)["operators"]) >= 2
    assert len(get(api, COMPARISON)["rows"]) > 0
