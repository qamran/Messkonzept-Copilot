"""Render a page region as a PNG (MKC-23.2, feature 31, design 8.1).

The bbox is `x0, top, x1, bottom` in PDF points from the top left of the page as shown (the
convention of `extract_text` and of the items' regions). The page and the bbox are checked
against the document before anything is drawn; the DPI cap is the caller's (the setting
`render_max_dpi`). PDFium crops on the bitmap, after the page's rotation, so the region is
the one pdfplumber reads. The same bytes, page, bbox and DPI give the same PNG. The PNG names
its document's sha256 in a text chunk (`mkc-document`, MKC-28), so `read_diagram` can refuse
a render of another document.

PDFium is not thread-safe (MKC-30.7): the API renders regions on FastAPI's threadpool, and
parallel use failed with "Data format error" or crashed the process. Every pypdfium2 use in
the process holds `PDFIUM_LOCK` from opening the document to closing it.
"""

import hashlib
import io
import threading
from dataclasses import dataclass

import pypdfium2 as pdfium  # type: ignore[import-untyped]  # no py.typed; comes with pdfplumber
from PIL import Image
from PIL.PngImagePlugin import PngInfo

DOCUMENT_KEY = "mkc-document"
TOLERANCE_PT = 0.01
"""How far past the page edge a bbox may reach (float noise from the segmenter)."""

PDFIUM_LOCK = threading.Lock()
"""The one lock for every pypdfium2 call in the process (PDFium is not thread-safe)."""


class RegionOutsidePage(ValueError):
    """The page is past the end, or the bbox reaches off the page."""


@dataclass(frozen=True)
class Rendered:
    png: bytes
    width: int
    height: int


def render_region(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float], dpi: int
) -> Rendered:
    """The region of `page` (1-based) inside `bbox`, rendered at `dpi`, as a PNG."""
    with PDFIUM_LOCK:
        image = _render(pdf, page, bbox, dpi)
    info = PngInfo()
    info.add_text(DOCUMENT_KEY, hashlib.sha256(pdf).hexdigest())
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", pnginfo=info)
    return Rendered(buffer.getvalue(), image.width, image.height)


def _render(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float], dpi: int
) -> Image.Image:
    """The cropped page as a PIL image; the caller holds `PDFIUM_LOCK`."""
    x0, top, x1, bottom = bbox
    document = pdfium.PdfDocument(pdf)
    try:
        if not 1 <= page <= len(document):
            raise RegionOutsidePage(f"page {page} is past the end ({len(document)} pages)")
        pdf_page = document[page - 1]
        try:
            width, height = pdf_page.get_size()  # as shown: the rotation is applied
            if (
                min(x0, top) < -TOLERANCE_PT
                or x1 > width + TOLERANCE_PT
                or bottom > height + TOLERANCE_PT
            ):
                raise RegionOutsidePage(
                    f"bbox {list(bbox)} reaches off page {page} ({width:g} x {height:g} pt)"
                )
            crop = (max(x0, 0.0), max(height - bottom, 0.0), max(width - x1, 0.0), max(top, 0.0))
            bitmap = pdf_page.render(scale=dpi / 72, crop=crop)
            try:  # a copy, so the image never points into a bitmap freed outside the lock
                image: Image.Image = bitmap.to_pil().copy()
            finally:
                bitmap.close()
        finally:
            pdf_page.close()
    finally:
        document.close()
    return image


def page_size(pdf: bytes, page: int) -> tuple[float, float] | None:
    """The size of `page` (1-based) as shown, in points; None past the end."""
    with PDFIUM_LOCK:
        document = pdfium.PdfDocument(pdf)
        try:
            if not 1 <= page <= len(document):
                return None
            pdf_page = document[page - 1]
            try:
                width, height = pdf_page.get_size()
            finally:
                pdf_page.close()
            return float(width), float(height)
        finally:
            document.close()


def rendered_from(png: bytes) -> str | None:
    """The hash of the document a PNG of `render_region` was drawn from; None for any other
    image (MKC-28: `read_diagram` takes only renders of the item's own document)."""
    try:
        with Image.open(io.BytesIO(png)) as image:
            value = getattr(image, "text", {}).get(DOCUMENT_KEY)
    except (OSError, ValueError):
        return None
    return value if isinstance(value, str) else None
