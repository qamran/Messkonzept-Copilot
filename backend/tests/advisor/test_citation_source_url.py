"""MKC-595 (the coordinator, 08.12.2026): each advisor citation carries `source_url`, as the
catalogue's concepts do (`tests/catalogue/test_catalogue_documents.py`): the URL of the
`source_document` whose `sha256` is the cited document (the exact edition), else the
allow-list URL of the recommendation's operator, else null. Set by `recommend_site`, so the
recommend route and the public demo's examples both carry it.

The scenario operator (`musterstadt-netz`) is on no allow-list, so without an edition the link
is null; the allow-list branch is pinned on the shared helper with a listed operator.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Operator, SourceDocument
from mkc.extraction.operators import load_operators
from mkc.extraction.sources import source_links
from tests.advisor.scenarios import OPERATOR, facts, pv
from tests.advisor.test_recommend_api import HASH, api, post  # noqa: F401 (the fixture)

EDITION_URL = "https://www.musterstadt-netz.example/synthetic-messkonzepte.pdf"
BERLIN = "stromnetz-berlin"


def _sessions(database_env: URL) -> sessionmaker[Session]:
    return sessionmaker(create_engine(database_env))


def _clear(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        session.execute(delete(SourceDocument))
        session.execute(delete(Operator).where(Operator.id == OPERATOR))


def _edition(sessions: sessionmaker[Session], sha256: str) -> None:
    with sessions.begin() as session:
        session.add(Operator(id=OPERATOR, name="Synthetic", voltage_level="NS", url=EDITION_URL))
        session.flush()
        session.add(
            SourceDocument(operator_id=OPERATOR, edition=1, url=EDITION_URL, sha256=sha256,
                           page_count=9, fetched_at=datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
        )  # fmt: skip


def _citations(api: TestClient) -> list[dict[str, object]]:  # noqa: F811
    site = facts(pv=pv(generation_metered=True) | {"several_plants": False})
    response = post(api, site.model_dump(mode="json"))
    assert response.status_code == 200, response.text
    citations = response.json()["citations"]
    assert citations  # anchor: there is something to link
    return list(citations)


def test_a_citation_of_an_unlisted_operator_without_an_edition_has_no_link(
    api: TestClient,  # noqa: F811
    database_env: URL,
) -> None:
    _clear(_sessions(database_env))
    for citation in _citations(api):
        assert "source_url" in citation
        assert citation["source_url"] is None


def test_a_citation_links_the_exact_edition(
    api: TestClient,  # noqa: F811
    database_env: URL,
) -> None:
    sessions = _sessions(database_env)
    _clear(sessions)
    _edition(sessions, HASH)
    try:
        for citation in _citations(api):
            assert citation["document"] == HASH
            assert citation["source_url"] == EDITION_URL
    finally:
        _clear(sessions)


def test_the_helper_prefers_the_edition_then_the_allow_list(database_env: URL) -> None:
    sessions = _sessions(database_env)
    _clear(sessions)
    _edition(sessions, HASH)
    other = "c" * 64
    try:
        with sessions() as session:
            links = source_links(session, {HASH, other})
        assert links.url(HASH, OPERATOR) == EDITION_URL
        assert links.url(HASH, BERLIN) == EDITION_URL  # the exact edition wins
        assert links.url(other, BERLIN) == load_operators()[BERLIN].url
        assert links.url(other, OPERATOR) is None
    finally:
        _clear(sessions)
