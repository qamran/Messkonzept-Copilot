"""MKC-30.8 (a bug the user hit in `/review`, 01.12.2026): blind regions came back 401.

The blind panel shows every key of the split file (about 45) and fires every region request at
once. The blind route segmented the whole PDF on every request (about 2 s of pdfplumber on the
Berlin PDF), so the sync routes filled FastAPI's threadpool; the sync auth dependency of the
later requests waited for a free thread and checked a Clerk token (60 s life) after it had
expired.

- A document is segmented once, however many requests ask for its regions at once; a new
  edition (another hash) is segmented anew.
- Region work never holds the threadpool the auth check needs: while renders are stuck, an
  admin request still answers.

The tests use one context-managed `TestClient` (one event loop, one threadpool), as uvicorn
does; without `with`, each request would get its own loop and its own pool.
"""

import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction import segment
from tests.extraction.diagrams import BERLIN, sha
from tests.review.desk import BLIND, PRINTED_PDF, Desk, admin, client, region_path

REQUESTS = 45
"""As many region requests as the blind panel fires at once (the split file's keys)."""
KEY = f"{BERLIN}:3"
BLIND_REGION = f"/api/review/blind/{KEY}/region"


def _unique(pdf: bytes) -> bytes:
    """The same PDF with another hash (a trailing comment), so no cache from another test
    already holds its regions."""
    return pdf + f"\n% {uuid.uuid4().hex}\n".encode()


def _count_segmentations(monkeypatch: pytest.MonkeyPatch, delay: float = 0.2) -> Counter[str]:
    """Count the Berlin segmenter's calls per document hash; each call takes `delay` seconds
    more, so parallel requests overlap as they do on the real PDF."""
    real = segment.SEGMENTERS[BERLIN]
    calls: Counter[str] = Counter()

    def counted(pdf: bytes) -> Any:
        calls[sha(pdf)] += 1
        time.sleep(delay)
        return real(pdf)

    monkeypatch.setitem(segment.SEGMENTERS, BERLIN, counted)
    return calls


def _burst(api: TestClient, paths: list[str], headers: dict[str, str]) -> list[Any]:
    def get(path: str) -> Any:
        try:
            return api.get(path, headers=headers)
        except Exception as error:  # reported by the test
            return error

    with ThreadPoolExecutor(len(paths)) as pool:
        return list(pool.map(get, paths))


def _bad(results: list[Any]) -> list[Any]:
    return [
        r if isinstance(r, Exception) else (r.status_code, r.text[:80])
        for r in results
        if isinstance(r, Exception) or r.status_code != 200
    ]


def test_parallel_blind_regions_segment_the_document_once(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _count_segmentations(monkeypatch)
    desk = Desk(sessions, pdf=_unique(PRINTED_PDF))
    with client(desk.store) as api:
        results = _burst(api, [BLIND_REGION] * REQUESTS, admin())
    assert _bad(results) == []
    assert calls == {desk.digest: 1}


def test_a_new_edition_is_segmented_anew(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _count_segmentations(monkeypatch, delay=0.0)
    first = Desk(sessions, pdf=_unique(PRINTED_PDF))
    with client(first.store) as api:
        assert api.get(BLIND_REGION, headers=admin()).status_code == 200
        second = Desk(sessions, pdf=_unique(PRINTED_PDF), store=first.store, edition=2)
        assert api.get(BLIND_REGION, headers=admin()).status_code == 200
        assert api.get(BLIND_REGION, headers=admin()).status_code == 200
    assert calls == {first.digest: 1, second.digest: 1}


def _stuck_renders(monkeypatch: pytest.MonkeyPatch) -> tuple[threading.Event, Callable[[], int]]:
    """Every region render waits until the returned event is set; the counter says how many
    renders have started."""
    from mkc.api import review

    release = threading.Event()
    started = Counter[str]()
    lock = threading.Lock()
    real = review.render_region

    def stuck(*args: Any, **kwargs: Any) -> Any:
        with lock:
            started["n"] += 1
        release.wait(timeout=60)
        return real(*args, **kwargs)

    monkeypatch.setattr(review, "render_region", stuck)
    return release, lambda: started["n"]


def test_stuck_region_renders_do_not_starve_the_auth_check(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    desk = Desk(sessions, pdf=_unique(PRINTED_PDF))
    drafts = [desk.pending(f"Konzept {n}", concept_key=f"3.{n}")[0] for n in range(5)]
    paths = [BLIND_REGION] * (REQUESTS - len(drafts)) + [region_path(d) for d in drafts]
    release, started = _stuck_renders(monkeypatch)
    probe: dict[str, Any] = {}
    with client(desk.store) as api:
        burst = threading.Thread(target=lambda: probe.update(burst=_burst(api, paths, admin())))
        burst.start()
        try:
            deadline = time.monotonic() + 30
            while started() == 0 and time.monotonic() < deadline:
                time.sleep(0.05)
            time.sleep(1.0)  # let the rest of the burst reach the server
            answer = threading.Thread(
                target=lambda: probe.update(blind=api.get(BLIND, headers=admin()))
            )
            answer.start()
            answer.join(timeout=5)
            answered = "blind" in probe
        finally:
            release.set()
            burst.join(timeout=120)
    assert answered, "the admin request waited behind the stuck region renders"
    assert probe["blind"].status_code == 200
    assert _bad(probe["burst"]) == []
