"""MKC-41 mutation pass (test agent): tests for the survivors of `mkc/api/catalogue.py`.

- Rows are sorted by code whatever the order the records were stored in (dataset A in
  storage order already gives sorted codes, so dropping the sort survived).
- `concept_key` is the record's column, not the body's number (the fixtures used the number
  as the key, so reading the number survived).
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.advisor.test_rules_api import user
from tests.catalogue import shelf
from tests.catalogue.shelf import B44, BERLIN, CATALOGUE, COMPARISON, DATASET_A, HASH, seed


@pytest.fixture
def api(engine: Engine) -> TestClient:
    return shelf.client()


def test_rows_are_sorted_by_code_whatever_the_storage_order(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, list(reversed(DATASET_A)))  # the highest code is stored first

    response = api.get(COMPARISON, headers=user())

    assert response.status_code == 200, response.text
    codes = [row["code"] for row in response.json()["rows"]]
    assert len(codes) == 4
    assert codes == sorted(codes)


def test_the_concept_key_is_the_record_column(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    body = B44.body()
    with sessions.begin() as session:
        session.add(
            Messkonzept(
                document_hash=HASH[BERLIN],
                concept_key="key-4.4",  # differs from the printed number "4.4"
                body=body,
                body_hash=body_hash(body),
                approved_by="user_synthetic_approver",
                approved_at=datetime(2026, 12, 2, 9, 0, tzinfo=UTC),
            )
        )

    catalogue = api.get(CATALOGUE, headers=user())
    comparison = api.get(COMPARISON, headers=user())

    assert catalogue.status_code == 200 and comparison.status_code == 200
    [operator] = catalogue.json()["operators"]
    [concept] = operator["concepts"]
    assert (concept["concept_key"], concept["number"]) == ("key-4.4", "4.4")
    [row] = comparison.json()["rows"]
    [entry] = row["by_operator"][BERLIN]
    assert (entry["concept_key"], entry["number"]) == ("key-4.4", "4.4")
