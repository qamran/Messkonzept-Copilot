"""MKC-595 (the user, 08.12.2026): "view the source document" from the catalogue.

- Every catalogue concept (`GET /api/catalogue`, and each comparison entry and `no_lbs` item)
  carries `source_url`: the URL of the `source_document` whose `sha256` is the record's
  `document_hash` (the exact edition) when there is one, else the allow-list URL
  (`operators.yaml`) of the record's operator, else null.
- `GET /api/catalogue/documents/{document_hash}`, any signed-in user: the stored PDF as
  `application/pdf`, shown inline. The hash must be 64 lower-case hex characters (422); a hash
  that no catalogue record names is 404 even when its blob is stored (no reading of arbitrary
  blobs); a catalogue hash whose PDF is not stored is 404. Read-only, no model call.

All records are synthetic (`shelf.py`); the PDF bytes are a made-up stub, never a real PDF.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.api import review
from mkc.db.models import Operator, SourceDocument
from mkc.extraction.operators import load_operators
from mkc.harness.blobs import PREFIX
from tests.advisor.test_rules_api import user
from tests.catalogue import shelf
from tests.catalogue.shelf import (
    B44,
    BERLIN,
    CATALOGUE,
    COMPARISON,
    HASH,
    MA2_F,
    MUSTER,
    S1,
    S35,
    SACHSEN,
    seed,
)
from tests.extraction.conftest import MemoryStore

DOCUMENTS = "/api/catalogue/documents"
PDF = b"%PDF-1.4\n% synthetic stub, not a real document\n%%EOF\n"
EDITION_URL = "https://www.stromnetz.berlin/files/synthetic-edition-1.pdf"
MUSTER_URL = "https://www.musterstadt-netz.example/synthetic.pdf"
UNKNOWN = "a" * 64
"""A well-formed hash that no catalogue record names."""


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def api(engine: Engine, store: MemoryStore) -> TestClient:
    client = shelf.client()
    client.app.dependency_overrides[review.get_blob_store] = lambda: store  # type: ignore[attr-defined]
    return client


def edition(sessions: sessionmaker[Session], operator: str, sha256: str, url: str) -> None:
    """A fetched edition of `operator`'s catalogue (the operator row first: its foreign key)."""
    with sessions.begin() as session:
        name = f"Synthetic {operator}"
        session.add(Operator(id=operator, name=name, voltage_level="NS", url=url))
        session.flush()
        session.add(
            SourceDocument(operator_id=operator, edition=1, url=url, sha256=sha256, page_count=3,
                           fetched_at=datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
        )  # fmt: skip


def concepts(api: TestClient) -> dict[str, dict[str, Any]]:
    response = api.get(CATALOGUE, headers=user())
    assert response.status_code == 200, response.text
    return {
        f"{entry['operator_id']}/{c['number']}": c
        for entry in response.json()["operators"]
        for c in entry["concepts"]
    }


def comparison(api: TestClient) -> Any:
    response = api.get(COMPARISON, headers=user())
    assert response.status_code == 200, response.text
    return response.json()


# --- source_url -----------------------------------------------------------------------------


def test_without_a_fetched_edition_the_url_is_the_allow_lists(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, [B44, S35, MA2_F])
    allow = load_operators()

    shown = concepts(api)

    assert shown[f"{BERLIN}/4.4"]["source_url"] == allow[BERLIN].url
    assert shown[f"{SACHSEN}/3-5"]["source_url"] == allow[SACHSEN].url
    assert shown[f"{MUSTER}/A-2"]["source_url"] is None  # on no list, no edition: no link


def test_the_exact_edition_wins_over_the_allow_list(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, [B44, S35, MA2_F])
    edition(sessions, BERLIN, HASH[BERLIN], EDITION_URL)
    edition(sessions, MUSTER, HASH[MUSTER], MUSTER_URL)
    edition(sessions, SACHSEN, UNKNOWN, "https://www.sachsen-netze.de/other-edition.pdf")

    shown = concepts(api)

    assert shown[f"{BERLIN}/4.4"]["source_url"] == EDITION_URL
    assert shown[f"{MUSTER}/A-2"]["source_url"] == MUSTER_URL
    # Sachsen's only edition has another hash: not this record's document, so the allow-list.
    assert shown[f"{SACHSEN}/3-5"]["source_url"] == load_operators()[SACHSEN].url


def test_the_comparison_entries_carry_the_source_url(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, [B44, S35, S1, MA2_F])
    edition(sessions, BERLIN, HASH[BERLIN], EDITION_URL)
    allow = load_operators()

    body = comparison(api)

    urls = {
        (operator, e["number"]): e["source_url"]
        for row in body["rows"]
        for operator, entries in row["by_operator"].items()
        for e in entries
    }
    assert urls[(BERLIN, "4.4")] == EDITION_URL
    assert urls[(SACHSEN, "3-5")] == allow[SACHSEN].url
    assert urls[(MUSTER, "A-2")] is None
    [apart] = body["no_lbs"]
    assert apart["source_url"] == allow[SACHSEN].url


# --- the stored copy --------------------------------------------------------------------------


def test_any_signed_in_user_gets_the_stored_pdf_inline(
    api: TestClient, sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    seed(sessions, [B44])
    store.data[PREFIX + HASH[BERLIN]] = PDF

    response = api.get(f"{DOCUMENTS}/{HASH[BERLIN]}", headers=user())  # no admin role

    assert response.status_code == 200, response.text
    assert response.content == PDF
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")


def test_the_stored_pdf_needs_a_signed_in_user(
    api: TestClient, sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    seed(sessions, [B44])
    store.data[PREFIX + HASH[BERLIN]] = PDF
    assert api.get(f"{DOCUMENTS}/{HASH[BERLIN]}", headers=user()).status_code == 200  # anchor
    assert api.get(f"{DOCUMENTS}/{HASH[BERLIN]}").status_code == 401


@pytest.mark.parametrize(
    "bad",
    ["B" * 64, "b" * 63, "b" * 65, "g" * 64, "b" * 63 + "%2F", "..%2F..%2Fsecret"],
)
def test_a_malformed_hash_is_refused(
    api: TestClient, sessions: sessionmaker[Session], store: MemoryStore, bad: str
) -> None:
    seed(sessions, [B44])
    store.data[PREFIX + HASH[BERLIN]] = PDF
    assert api.get(f"{DOCUMENTS}/{HASH[BERLIN]}", headers=user()).status_code == 200  # anchor
    assert api.get(f"{DOCUMENTS}/{bad}", headers=user()).status_code in (404, 422)
    if "%" not in bad:
        assert api.get(f"{DOCUMENTS}/{bad}", headers=user()).status_code == 422


def test_a_hash_no_record_names_is_not_served_even_when_stored(
    api: TestClient, sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    seed(sessions, [B44])
    store.data[PREFIX + HASH[BERLIN]] = PDF
    store.data[PREFIX + UNKNOWN] = b"%PDF-1.4 another synthetic blob"
    assert api.get(f"{DOCUMENTS}/{HASH[BERLIN]}", headers=user()).status_code == 200  # anchor
    assert api.get(f"{DOCUMENTS}/{UNKNOWN}", headers=user()).status_code == 404


def test_a_catalogue_document_that_is_not_stored_is_404(
    api: TestClient, sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    seed(sessions, [B44, S35])
    store.data[PREFIX + HASH[BERLIN]] = PDF
    assert api.get(f"{DOCUMENTS}/{HASH[BERLIN]}", headers=user()).status_code == 200  # anchor
    assert api.get(f"{DOCUMENTS}/{HASH[SACHSEN]}", headers=user()).status_code == 404


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_the_stored_pdf_route_is_read_only(
    api: TestClient, sessions: sessionmaker[Session], store: MemoryStore, method: str
) -> None:
    seed(sessions, [B44])
    store.data[PREFIX + HASH[BERLIN]] = PDF
    path = f"{DOCUMENTS}/{HASH[BERLIN]}"
    assert api.get(path, headers=user()).status_code == 200  # the route exists
    assert api.request(method.upper(), path, headers=user(), json={}).status_code == 405
