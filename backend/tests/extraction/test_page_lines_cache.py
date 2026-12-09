"""MKC-617: `page_lines` parses a PDF page once per process (the user, 09.12.2026: the review
queue took 65 s for 46 drafts, each re-parsing the same Berlin pages with pdfplumber).

The opened document is kept by the PDF's content hash, so every crop of a page reuses its
parsed objects; the lines read are the same as from a fresh open. Another PDF never shares it.
"""

import threading

import pdfplumber
import pytest

from mkc.extraction import text
from mkc.extraction.text import PageNotFound, page_lines
from tests.extraction.conftest import make_pdf

TOP = (0.0, 0.0, 595.0, 421.0)
BOTTOM = (0.0, 421.0, 595.0, 842.0)


def _pdf(tag: str) -> bytes:
    return make_pdf([[f"1 Konzept {tag}", "Anwendung:"], ["2 Zweites", "LBS 9992 00000 003 4"]])


@pytest.fixture
def opens(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    text.clear_page_cache()
    calls: list[int] = []
    real = pdfplumber.open

    def counting(*args, **kwargs):  # type: ignore[no-untyped-def]
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(text.pdfplumber, "open", counting)
    return calls


def _fresh(pdf: bytes, page: int, bbox: tuple[float, float, float, float] | None) -> list[str]:
    with pdfplumber.open(__import__("io").BytesIO(pdf)) as doc:
        view = doc.pages[page - 1]
        if bbox is not None:
            view = view.crop(bbox)
        return sorted(
            (r["text"] for r in view.extract_text_lines(return_chars=True) if r["text"]),
        )


def test_the_same_pdf_is_opened_once_for_every_crop(opens: list[int]) -> None:
    pdf = _pdf("A")
    first = page_lines(pdf, 1, TOP)
    again = page_lines(pdf, 1, BOTTOM)
    whole = page_lines(pdf, 2)
    assert len(opens) == 1
    assert [x.text for x in first] == ["1 Konzept A", "Anwendung:"]
    assert again == []
    assert [x.text for x in whole] == ["2 Zweites", "LBS 9992 00000 003 4"]


def test_the_lines_match_a_fresh_read(opens: list[int]) -> None:
    pdf = _pdf("B")
    for page, bbox in [(1, TOP), (1, None), (2, None), (2, BOTTOM)]:
        assert sorted(x.text for x in page_lines(pdf, page, bbox)) == _fresh(pdf, page, bbox)


def test_another_pdf_is_never_served_from_the_cache(opens: list[int]) -> None:
    a, b = _pdf("A"), _pdf("B")
    assert next(x.text for x in page_lines(a, 1, TOP)) == "1 Konzept A"
    assert next(x.text for x in page_lines(b, 1, TOP)) == "1 Konzept B"
    assert len(opens) == 2


def test_a_page_outside_the_document_still_fails(opens: list[int]) -> None:
    with pytest.raises(PageNotFound):
        page_lines(_pdf("C"), 3)


def test_threads_reading_one_pdf_get_the_same_lines(opens: list[int]) -> None:
    pdf = _pdf("D")
    results: list[list[str]] = []

    def read() -> None:
        results.append([x.text for x in page_lines(pdf, 1)])

    threads = [threading.Thread(target=read) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == [["1 Konzept D", "Anwendung:"]] * 8
    assert len(opens) == 1


def test_validations_words_reuse_the_kept_document(opens: list[int]) -> None:
    from mkc.extraction.validate import read_region

    pdf = _pdf("E")
    region = read_region(pdf, {"page": 1, "bbox": list(TOP)})
    assert "1 Konzept E" in region.lines
    assert len(opens) == 1  # page_lines, the reader and the words share one open


def test_a_crop_read_again_is_not_read_twice(
    opens: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf = _pdf("F")
    first = page_lines(pdf, 1, TOP)
    monkeypatch.setattr(text, "_document", lambda _pdf: pytest.fail("read the page again"))
    assert page_lines(pdf, 1, TOP) == first
    assert page_lines(pdf, 1, TOP) is not first  # a copy: callers can't change the kept lines
