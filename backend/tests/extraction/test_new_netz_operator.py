"""MKC-56 (wave 15, lane A2, ruling A2-1): NEW Netz on the allow-list and in `operators.yaml`.

Pinned: `backend/data/operators.yaml` has an entry `new-netz` ("NEW Netz GmbH",
Mönchengladbach) with the dated catalogue URL exactly as below (the space in the file name is
`%20`) and `allowed_hosts: [www.new-netz.de]`. The allow-list's URL rules accept it, and the
fetch requests that URL byte for byte (not decoded to a space, not encoded twice to `%2520`).
A new edition changes the URL: a config change (the runbook says so, `test_mkc56_docs.py`).
"""

from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session, sessionmaker

from tests.extraction.conftest import FakeGet, MemoryStore
from tests.extraction.new_netz_pdf import new_netz_pdf

OPERATORS_YAML = Path(__file__).resolve().parents[2] / "data" / "operators.yaml"
OPERATOR_ID = "new-netz"
URL = "https://www.new-netz.de/mediathek/2025-09-10__Messkonzepte-NEW%20Netz.pdf"
HOST = "www.new-netz.de"
RAW_PATH = b"/mediathek/2025-09-10__Messkonzepte-NEW%20Netz.pdf"


def _entry() -> dict[str, Any]:
    import yaml

    data = yaml.safe_load(OPERATORS_YAML.read_text("utf-8"))
    found = [e for e in data["operators"] if e.get("id") == OPERATOR_ID]
    assert len(found) == 1, f"one `{OPERATOR_ID}` entry in {OPERATORS_YAML.name}"
    return dict(found[0])


def test_operators_yaml_lists_new_netz_with_the_dated_url() -> None:
    entry = _entry()
    assert entry["name"] == "NEW Netz GmbH"
    assert entry["voltage_level"] == "NS"
    assert entry["url"] == URL
    assert entry["allowed_hosts"] == [HOST]


def test_the_other_operators_stay() -> None:
    import yaml

    ids = [e["id"] for e in yaml.safe_load(OPERATORS_YAML.read_text("utf-8"))["operators"]]
    assert ids[:2] == ["stromnetz-berlin", "sachsennetze"]
    assert ids.count(OPERATOR_ID) == 1
    assert len(ids) == len(set(ids))


def test_load_operators_reads_new_netz() -> None:
    from mkc.extraction.operators import load_operators

    op = load_operators()[OPERATOR_ID]
    assert (op.id, op.name, op.voltage_level) == (OPERATOR_ID, "NEW Netz GmbH", "NS")
    assert op.url == URL
    assert op.allowed_hosts == (HOST,)


def test_the_allow_list_rules_accept_the_url() -> None:
    from mkc.extraction.fetch import is_allowed_url
    from mkc.extraction.operators import load_operators

    op = load_operators()[OPERATOR_ID]
    assert is_allowed_url(op.url, op.allowed_hosts) is True
    # The host is exact: no other host or subdomain of it is allowed by this entry.
    assert is_allowed_url("https://new-netz.de/mediathek/x.pdf", op.allowed_hosts) is False
    assert is_allowed_url("https://cdn.www.new-netz.de/x.pdf", op.allowed_hosts) is False


def test_http_get_requests_the_url_with_its_space_encoded_once() -> None:
    from mkc.extraction.fetch import http_get
    from mkc.extraction.operators import load_operators

    op = load_operators()[OPERATOR_ID]
    seen: list[httpx.URL] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request.url)
        return httpx.Response(200, content=b"%PDF-1.4 fake")

    got = http_get(op.url, transport=httpx.MockTransport(answer), allowed_hosts=op.allowed_hosts)
    (url,) = seen
    assert url.host == HOST
    assert url.raw_path == RAW_PATH
    assert got.url == URL


def test_fetch_document_fetches_new_netz_from_its_url(
    sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    from mkc.extraction.fetch import fetch_document
    from mkc.extraction.segment import segment_document

    get = FakeGet([(URL, new_netz_pdf())])
    doc = fetch_document(OPERATOR_ID, sessions=sessions, store=store, get=get)
    assert get.calls == [URL]
    assert (doc.operator_id, doc.url, doc.page_count, doc.edition) == (OPERATOR_ID, URL, 11, 1)
    hints = [r.number_hint for r in segment_document(doc, store=store)]
    assert hints == ["0", "1", "2", "2a", "5", "6", "7", "8", "8a", "8b"]
