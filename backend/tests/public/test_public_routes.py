"""MKC-43 (feature 61): the public read-only routes. See `stage.py` for the pinned interface.

Coordinator ruling 1: no sign-in, zero model calls, GET only, no database write; the
catalogue and the comparison are the approved records only, the same JSON the signed-in
routes give (MKC-41). The admin routes of the catalogue (`/{record_id}`, the revision) are
never re-exposed under the prefix.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.api.public import DEFAULT_SITES
from mkc.models.client import ModelClient
from tests.advisor.test_rules_api import user
from tests.catalogue.shelf import (
    BERLIN,
    CATALOGUE,
    CODE_PENDING,
    COMPARISON,
    DATASET_A,
    DATASET_B,
    Rec,
    seed,
)
from tests.public.stage import (
    NAMED,
    PUBLIC_CATALOGUE,
    PUBLIC_COMPARISON,
    PUBLIC_EXAMPLES,
    app_client,
    db_writes,
    public_paths,
    spy_on_model_clients,
)
from tests.review.desk import Desk


@pytest.fixture
def api(engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> TestClient:
    """The app over the emptied test database; a high limit, so only the limit tests hit it;
    the examples file in `tmp_path` (not built: the route computes the examples)."""
    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("MKC_DEMO_EXAMPLES_FILE", str(tmp_path / "demo_examples.json"))
    return app_client()


def public_get(api: TestClient, path: str) -> Any:
    response = api.get(path)
    assert response.status_code == 200, f"{path}: {response.status_code} {response.text}"
    return response.json()


# --- the routes exist and need no sign-in ---------------------------------------------------


def test_the_named_public_routes_exist(api: TestClient) -> None:
    assert set(NAMED) <= set(public_paths(api))


@pytest.mark.parametrize("path", NAMED)
def test_a_public_route_answers_without_a_token(
    api: TestClient, sessions: sessionmaker[Session], path: str
) -> None:
    seed(sessions, DATASET_A)
    public_get(api, path)


def test_the_examples_without_a_stored_file_are_computed(api: TestClient) -> None:
    """Decision 155 (coordinator ruling of 03.12.2026): no file is needed. The default sites
    are computed; with an empty catalogue each one honestly says that nothing fits."""
    examples = public_get(api, PUBLIC_EXAMPLES)["examples"]

    assert [e["id"] for e in examples] == [site.id for site in DEFAULT_SITES]
    for example in examples:
        assert example["recommendation"]["status"] == "none"
        assert example["recommendation"]["concepts"] == []
        assert example["recommendation"]["legal_reasons"] is None


# --- the catalogue and the comparison: the signed-in view, public ---------------------------


@pytest.mark.parametrize("dataset", [DATASET_A, DATASET_B], ids=["A", "B"])
def test_the_public_catalogue_is_the_signed_in_catalogue(
    api: TestClient, sessions: sessionmaker[Session], dataset: tuple[Rec, ...]
) -> None:
    seed(sessions, dataset)
    for public, signed_in in ((PUBLIC_CATALOGUE, CATALOGUE), (PUBLIC_COMPARISON, COMPARISON)):
        private = api.get(signed_in, headers=user())
        assert private.status_code == 200, private.text
        assert public_get(api, public) == private.json()


def test_a_draft_waiting_for_approval_is_never_public(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, DATASET_A)
    pending = Rec(BERLIN, "9.9", "Synthetic draft still pending", 7,
                  ((CODE_PENDING, "stated", None),))  # fmt: skip
    Desk(sessions, operator_id=BERLIN).pending(
        pending.title, concept_key=pending.concept_key, body=pending.body()
    )

    for path in NAMED:
        text = str(public_get(api, path))
        assert pending.title not in text
        assert CODE_PENDING not in text
        assert "approved_by" not in text


def test_no_admin_route_is_public(api: TestClient, sessions: sessionmaker[Session]) -> None:
    [record_id] = seed(sessions, DATASET_A[:1])
    assert api.get(f"{PUBLIC_CATALOGUE}/{record_id}").status_code == 404
    revision = api.post(f"{PUBLIC_CATALOGUE}/{record_id}/revision", json={"body": {}})
    assert revision.status_code in (404, 405)
    assert all("{" not in path for path in public_paths(api))  # no path parameter at all


# --- the three named tests of the ticket ----------------------------------------------------


def test_public_routes_make_no_model_calls(
    engine: Engine, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    seed(sessions, DATASET_A)
    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("MKC_DEMO_EXAMPLES_FILE", str(tmp_path / "demo_examples.json"))
    calls = spy_on_model_clients(monkeypatch)  # before the app: a client built there counts
    api = app_client()
    paths = public_paths(api)
    assert set(NAMED) <= set(paths)

    for path, methods in paths.items():
        if "GET" in methods:
            public_get(api, path)

    assert calls == []


def test_public_routes_are_read_only(api: TestClient, sessions: sessionmaker[Session]) -> None:
    seed(sessions, DATASET_A)
    paths = public_paths(api)
    assert set(NAMED) <= set(paths)
    for path, methods in paths.items():
        assert methods <= {"GET", "HEAD"}, f"{path} accepts {sorted(methods)}"

    with db_writes() as writes:
        for path in NAMED:
            public_get(api, path)
            for method in ("POST", "PUT", "PATCH", "DELETE"):
                response = api.request(method, path, json={})
                assert response.status_code == 405, f"{method} {path}: {response.status_code}"

    assert writes == []


# --- the instruments themselves (guards: green today) ---------------------------------------


def test_the_write_detector_sees_a_seed(sessions: sessionmaker[Session]) -> None:
    with db_writes() as writes:
        seed(sessions, DATASET_A[:1])
    assert any(w.lstrip().upper().startswith("INSERT") for w in writes)


def test_the_model_spy_sees_a_client_being_built(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = spy_on_model_clients(monkeypatch)
    with pytest.raises(RuntimeError):
        ModelClient.from_settings(None)  # type: ignore[arg-type]
    assert calls == ["ModelClient.from_settings"]


def test_the_spy_and_detector_stay_silent_on_the_signed_in_catalogue(
    api: TestClient, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(sessions, DATASET_A)
    calls = spy_on_model_clients(monkeypatch)
    with db_writes() as writes:
        for path in (CATALOGUE, COMPARISON):
            assert api.get(path, headers=user()).status_code == 200
    assert (calls, writes) == ([], [])


@pytest.mark.parametrize("path", [CATALOGUE, COMPARISON])
def test_the_signed_in_catalogue_still_needs_a_token(api: TestClient, path: str) -> None:
    assert api.get(path).status_code == 401
