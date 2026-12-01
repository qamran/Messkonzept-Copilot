"""MKC-30.7 (a bug the user hit in `/review`): the page loads every draft's region at once.

FastAPI runs the sync region routes in its threadpool, so several requests open the PDF with
PDFium at the same moment. PDFium is not thread-safe: without a lock most of them failed with
`PdfiumError: Failed to load document (PDFium: Data format error)`. Every call from many
threads must succeed: the render, the page box, and both region routes.

Without the lock PDFium can also crash the interpreter (a Windows access violation), which
would end the whole test session. So the threaded tests run in a child pytest process
(`test_parallel_pdfium_use_in_a_child_process`); in this process they are skipped.
"""

import os
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction.render import render_region
from tests.extraction.diagrams import BBOX, PV_PAGE, catalogue_pdf
from tests.review.desk import Desk, admin, client, region_path

THREADS = 12
CALLS = 48
CHILD = "MKC_REGION_THREADS_CHILD"

child_only = pytest.mark.skipif(
    os.environ.get(CHILD) != "1", reason="runs in the child process of the test below"
)


def test_parallel_pdfium_use_in_a_child_process() -> None:
    """The threaded tests in their own process: a crash fails this test, not the session."""
    backend = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:faulthandler", "-p", "no:cacheprovider",
         "-k", "many_threads or parallel_requests", str(Path(__file__).resolve())],
        cwd=backend, env={**os.environ, CHILD: "1"}, capture_output=True, text=True,
        timeout=300, check=False,
    )  # fmt: skip
    tail = (result.stdout + result.stderr)[-3000:]
    assert result.returncode == 0, f"exit {result.returncode}: {tail}"
    assert "3 passed" in result.stdout, tail


def _all_at_once(call: Callable[[], Any]) -> list[Any]:
    """`CALLS` calls on `THREADS` threads; each result, or the exception it raised."""

    def guarded(_: int) -> Any:
        try:
            return call()
        except Exception as error:  # reported by the test
            return error

    with ThreadPoolExecutor(THREADS) as pool:
        return list(pool.map(guarded, range(CALLS)))


@child_only
def test_render_region_from_many_threads_at_once() -> None:
    pdf = catalogue_pdf()
    serial = render_region(pdf, PV_PAGE, BBOX, 72)
    results = _all_at_once(lambda: render_region(pdf, PV_PAGE, BBOX, 72))
    failed = [r for r in results if isinstance(r, Exception)]
    assert failed == [], f"{len(failed)} of {CALLS} failed: {failed[:3]}"
    assert {r.png for r in results} == {serial.png}


@child_only
def test_the_page_box_from_many_threads_at_once() -> None:
    from mkc.api.review import _page_box

    pdf = catalogue_pdf()
    expected = _page_box(pdf, PV_PAGE)
    results = _all_at_once(lambda: _page_box(pdf, PV_PAGE))
    failed = [r for r in results if isinstance(r, Exception)]
    assert failed == [], f"{len(failed)} of {CALLS} failed: {failed[:3]}"
    assert set(results) == {expected}


@child_only
def test_the_region_routes_answer_parallel_requests(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    drafts = [desk.pending(f"Konzept {n}", concept_key=f"3.{n}")[0] for n in range(4)]
    api = client(desk.store)
    paths = [region_path(d) for d in drafts] + ["/api/review/blind/stromnetz-berlin:3/region"]
    headers = admin()
    count = iter(range(CALLS))

    def get() -> Any:
        return api.get(paths[next(count) % len(paths)], headers=headers)

    results = _all_at_once(get)
    bad = [r if isinstance(r, Exception) else (r.status_code, r.text[:80]) for r in results
           if isinstance(r, Exception) or r.status_code != 200]  # fmt: skip
    assert bad == [], f"{len(bad)} of {CALLS} failed: {bad[:3]}"
    assert all(r.headers["content-type"].startswith("image/png") for r in results)
