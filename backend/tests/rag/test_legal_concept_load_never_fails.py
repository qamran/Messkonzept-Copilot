"""MKC-394 review round 1, F1: a failed concept load never fails the recommendation.

Decision 192 (2): `find_legal_reasons` loads the recommended concepts (`recommended_concepts`,
through `load_concepts`) inside its savepoint and its never-fail block. A load that raises
leaves the search `unavailable`, never raising, with the caller's session still usable; the
recommend route stays 200 with the concept recommended and `legal_reasons` `unavailable`.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.advisor.scenarios import C3, facts, pv
from tests.advisor.test_rules_api import user
from tests.rag.why_fixtures import RECOMMEND, WhyApp, build_app

UNAVAILABLE = {"status": "unavailable", "passages": []}


@pytest.fixture
def dim() -> int:
    from mkc.rag.embeddings import EMBEDDING

    return EMBEDDING.dim


@pytest.fixture
def app(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


def _failing_load(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("the catalogue cannot be read")


def test_a_failed_concept_load_is_unavailable_and_the_session_stays_usable(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.rag import answer

    monkeypatch.setattr(answer, "load_concepts", _failing_load)

    with Session(app.engine) as session:
        session.execute(text("select 1"))  # the caller's transaction is open
        found = answer.find_legal_reasons(
            session,
            facts(pv=pv()),
            embedder=app.embedder,
            decisions=None,
            record_keys=[C3.record_key],
        )
        assert found.status == "unavailable", found
        assert not found.passages
        assert session.execute(text("select 1")).scalar_one() == 1


def test_the_route_stays_200_when_the_concept_load_fails(
    app: WhyApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.rag import answer

    monkeypatch.setattr(answer, "load_concepts", _failing_load)

    response = app.client.post(
        RECOMMEND, json=facts(pv=pv()).model_dump(mode="json"), headers=user()
    )

    assert response.status_code == 200, response.text
    rec = response.json()
    assert rec["concepts"], "the concept is still recommended"
    assert rec["legal_reasons"] == UNAVAILABLE, rec["legal_reasons"]
