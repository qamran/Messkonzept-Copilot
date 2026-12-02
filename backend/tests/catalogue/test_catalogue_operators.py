"""MKC-41 (coordinator ruling 1 on the test agent's open point): `GET /api/catalogue` lists
only the operators that have committed records. An operator with no record is not listed
with an empty list; an empty catalogue lists no operator at all."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.advisor.test_rules_api import user
from tests.catalogue import shelf
from tests.catalogue.shelf import B1, B44, BERLIN, CATALOGUE, DATASET_B, MUSTER, SACHSEN, seed


@pytest.fixture
def api(engine: Engine) -> TestClient:
    return shelf.client()


def operators(api: TestClient) -> list[str]:
    response = api.get(CATALOGUE, headers=user())
    assert response.status_code == 200, response.text
    return [entry["operator_id"] for entry in response.json()["operators"]]


def test_only_operators_with_committed_records_are_listed(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, [B44, B1])
    assert operators(api) == [BERLIN]


def test_every_operator_with_a_record_is_listed_sorted(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, DATASET_B)
    assert operators(api) == sorted([BERLIN, MUSTER, SACHSEN])


def test_an_empty_catalogue_lists_no_operator(api: TestClient) -> None:
    assert operators(api) == []
