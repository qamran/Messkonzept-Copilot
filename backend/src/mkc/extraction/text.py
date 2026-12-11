"""`extract_text` (feature 29, MKC-22.1, decision 76): the text fields of one concept region.

Read by layout, not by a model: pdfplumber's text lines inside the region's bbox, sorted top
to bottom, then

- `title`: the first line without its concept number, plus the lines below it in the same
  type size that follow at a line's pitch (a wrapped heading), up to `Anwendung:`;
- `applications`: the bullets of the list after `Anwendung:` that are not `LBS` bullets;
- `stated_lbs`: every `LBS` bullet: 13 ASCII digits (spaces between them allowed) and the
  text in brackets right after them. A code is kept as printed, also with a wrong check
  digit: it is what the operator stated, and `validate_draft` (MKC-28) judges it;
- `footnotes`: each line that starts with `*n)`, with the lines that go on below it; a
  marker inside that text starts the next footnote (Berlin page 22 prints `*2)` at the end
  of the line before its text); and (MKC-655, decision 308) each unmarked note paragraph
  printed under the diagram, verbatim, all in page order.

A note under the diagram is told by the drawing and the text column, not by its wording: the
drawing is the region's graphics (rects, lines, curves, images) above the first `*n)` line; a
note is a paragraph of lines below the drawing's lowest graphic and above that first footnote
that no other rule claims, each line starting at the text column's left edge (the title's
`x0`, within `EDGE` points). Diagram labels sit within the drawing's height, so they are no
note; a caption centred under the drawing and label fragments that reach below it start
inside the drawing, so they are no note either (MKC-668: Berlin pages 25 and 33). A region
with no graphics gets no note, and a caption or label printed at the text column's edge is
read as a note: the rule cannot tell it by layout.

A bullet, footnote or note that wraps goes on in the next line, at a line's pitch (at most
1.6 times the type size below), a bullet indented past its sign, a footnote level with its
marker. Diagram labels (`Z 1`, `G`, `*1` without a bracket) match none of the rules.
"""

import hashlib
import io
import math
import re
import threading
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import pdfplumber
from pdfplumber.pdf import PDF
from pydantic import BaseModel, ConfigDict

from mkc.extraction.cleantext import clean, join_lines
from mkc.extraction.draft import Formula
from mkc.extraction.segment import ConceptRegion

# The next line of a wrapped heading, bullet or footnote starts within this many type sizes.
PITCH = 1.6
# A note's line starts this close to the text column's left edge (the title's x0), in points.
EDGE = 2.0
_NUMBER = re.compile(r"^\d{1,2}(?:\.\d{1,2})*[a-z]?\s+")
_APPLICATIONS = re.compile(r"^Anwendung\s*:")
_BULLET = re.compile(r"^[•▪·]\s*")
_FOOTNOTE = re.compile(r"^\*\s?\d+\)")
# A footnote marker inside a footnote's text (printed at the end of the line before).
_MARKER_INSIDE = re.compile(r"\s(?=\*\s?\d+\))")
_LBS = re.compile(r"^LBS\s*((?:[0-9]\s*){12}[0-9])(?![0-9])\s*(?:\(([^)]*)\)?)?")


class StatedLbs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str  # 13 digits, spaces removed
    condition: str | None  # the text in brackets after the code


class TextFields(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    applications: list[str]
    footnotes: list[str]
    stated_lbs: list[StatedLbs]
    # Printed formulas: only an operator whose layout prints them fills them (NEW Netz,
    # MKC-56, decision 232); empty for Berlin and SachsenNetze, and left out of the
    # `extract_text` tool result when empty.
    formulas: list[Formula] = []


class PageNotFound(ValueError):
    """The page number is outside the document."""


@dataclass(frozen=True)
class _Line:
    text: str
    x0: float
    top: float
    size: float


def extract_text(pdf: bytes, region: ConceptRegion) -> TextFields:
    """The text fields of `region`; only words inside its bbox count."""
    return read_page(pdf, region.page, region.bbox)


def read_page(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float] | None = None
) -> TextFields:
    """The text fields of `page` (1-based) inside `bbox` (`x0, top, x1, bottom`, top-left
    origin), or of the whole page without one. The bbox is clipped to the page."""
    return fields_of(page_lines(pdf, page, bbox), page_graphics(pdf, page, bbox))


# MKC-617 (the user, 09.12.2026: the review queue took 65 s for 46 drafts): pdfplumber parses a
# page's objects once per page object, so the opened documents are kept by the PDF's content
# hash, a few at a time (oldest closed first). Every crop of a page then reuses its parsed
# objects; what is read from a crop is unchanged. pdfplumber objects are not thread-safe, so
# all reads hold one lock (the API serves requests on a threadpool).
_OPEN_DOCUMENTS = 4
_documents: OrderedDict[str, PDF] = OrderedDict()
_lock = threading.Lock()


# What a crop reads is kept too, by the PDF's hash, the page, what was read and the bbox (a
# revisit costs nothing); its own lock, never held while reading. Callers get a copy.
_KEPT_READS = 1024
_reads: OrderedDict[tuple[Any, ...], Any] = OrderedDict()
_reads_lock = threading.Lock()


def clear_page_cache() -> None:
    """Close and forget every kept document and read (tests)."""
    with _lock:
        while _documents:
            _documents.popitem(last=False)[1].close()
    with _reads_lock:
        _reads.clear()


def kept_read[T](pdf: bytes, key: tuple[Any, ...], compute: Callable[[], T]) -> T:
    """`compute()`'s result, kept by the PDF's hash and `key`; the caller copies it."""
    full = (hashlib.sha256(pdf).hexdigest(), *key)
    with _reads_lock:
        if full in _reads:
            _reads.move_to_end(full)
            return _reads[full]  # type: ignore[no-any-return]
    found = compute()
    with _reads_lock:
        _reads[full] = found
        while len(_reads) > _KEPT_READS:
            _reads.popitem(last=False)
    return found


def _document(pdf: bytes) -> PDF:
    """The opened document of `pdf`, kept by its hash; call with `_lock` held."""
    key = hashlib.sha256(pdf).hexdigest()
    found = _documents.get(key)
    if found is not None:
        _documents.move_to_end(key)
        return found
    opened = pdfplumber.open(io.BytesIO(pdf))
    _documents[key] = opened
    while len(_documents) > _OPEN_DOCUMENTS:
        _documents.popitem(last=False)[1].close()
    return opened


def on_page[T](pdf: bytes, page: int, read: Callable[[Any], T]) -> T:
    """`read` applied to `page` (1-based) of the kept document, under the lock."""
    with _lock:
        document = _document(pdf)
        if not 1 <= page <= len(document.pages):
            raise PageNotFound(f"page {page} is not in the document ({len(document.pages)} pages)")
        return read(document.pages[page - 1])


def page_lines(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float] | None = None
) -> list[_Line]:
    def read(view: Any) -> list[dict[str, Any]]:
        if bbox is not None:
            view = view.crop(_clip(bbox, float(view.width), float(view.height)))
        return list(view.extract_text_lines(return_chars=True))

    def compute() -> list[_Line]:
        lines = [_line(r) for r in on_page(pdf, page, read)]
        return sorted((x for x in lines if x.text), key=lambda x: (round(x.top, 1), x.x0))

    return list(kept_read(pdf, ("lines", page, bbox), compute))  # the lines are frozen


def page_graphics(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float] | None = None
) -> list[tuple[float, float]]:
    """The (top, bottom) of each rect, line, curve and image of the page inside `bbox`."""

    def read(view: Any) -> list[tuple[float, float]]:
        if bbox is not None:
            view = view.crop(_clip(bbox, float(view.width), float(view.height)))
        objects = [*view.rects, *view.lines, *view.curves, *view.images]
        return sorted((float(o["top"]), float(o["bottom"])) for o in objects)

    return list(kept_read(pdf, ("graphics", page, bbox), lambda: on_page(pdf, page, read)))


def fields_of(lines: list[_Line], graphics: list[tuple[float, float]] | None = None) -> TextFields:
    """The fields of the region's sorted lines; `graphics` (`page_graphics`) place the
    drawing, so the note under it is read (none without graphics)."""
    title, rest = _title(lines)
    after = next((i + 1 for i, x in enumerate(rest) if _APPLICATIONS.match(x.text)), None)
    applications: list[str] = []
    stated: list[StatedLbs] = []
    claimed = {after - 1} if after is not None else set()
    for start, end, text in _bullets(rest):
        claimed.update(range(start, end))
        found = _LBS.match(text)
        if found:
            code = re.sub(r"\s", "", found.group(1))
            condition = clean(found.group(2) or "") or None
            stated.append(StatedLbs(code=code, condition=condition))
        elif start == after:
            applications.append(text)
        if start == after:
            after = end  # the list after `Anwendung:` goes on with the next bullet
    marked, marked_lines = _footnotes(rest)
    edge = lines[0].x0 if lines else 0.0
    notes = _notes(rest, claimed | marked_lines, graphics or [], edge)
    footnotes = [text for _, text in sorted(marked + notes, key=lambda entry: entry[0])]
    return TextFields(
        title=title, applications=applications, footnotes=footnotes, stated_lbs=stated
    )


def _title(lines: list[_Line]) -> tuple[str, list[_Line]]:
    if not lines:
        return "", []
    first = lines[0]
    parts = [_NUMBER.sub("", first.text, count=1)]
    end = 1
    for prev, line in pairwise(lines):
        if (
            _APPLICATIONS.match(line.text)
            or abs(line.size - first.size) > 0.5
            or not _follows(prev, line)
        ):
            break
        parts.append(line.text)
        end += 1
    return join_lines(parts), lines[end:]


def _bullets(lines: list[_Line]) -> list[tuple[int, int, str]]:
    """(first line, line after it, the text without the sign, wrapped lines joined)."""
    out: list[tuple[int, int, str]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not _BULLET.match(line.text):
            i += 1
            continue
        parts, j = [_BULLET.sub("", line.text, count=1)], i + 1
        while (
            j < len(lines)
            and not _BULLET.match(lines[j].text)
            and lines[j].x0 > line.x0 + 2
            and _follows(lines[j - 1], lines[j])
        ):
            parts.append(lines[j].text)
            j += 1
        out.append((i, j, join_lines(parts)))
        i = j
    return out


def _footnotes(lines: list[_Line]) -> tuple[list[tuple[float, str]], set[int]]:
    """The marked footnotes, each with its first line's top, and the lines they take."""
    out: list[tuple[float, str]] = []
    taken: set[int] = set()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not _FOOTNOTE.match(line.text):
            i += 1
            continue
        parts, j = [line.text], i + 1
        while (
            j < len(lines)
            and not _FOOTNOTE.match(lines[j].text)
            and lines[j].x0 >= line.x0 - 2
            and _follows(lines[j - 1], lines[j])
        ):
            parts.append(lines[j].text)
            j += 1
        out += [(line.top, clean(x)) for x in _MARKER_INSIDE.split(join_lines(parts))]
        taken.update(range(i, j))
        i = j
    return out, taken


def _notes(
    lines: list[_Line], claimed: set[int], graphics: list[tuple[float, float]], edge: float
) -> list[tuple[float, str]]:
    """The unmarked note paragraphs under the drawing (MKC-655, decision 308), each with its
    first line's top: lines below the drawing's lowest graphic and above the first `*n)`
    line that no other rule took and that start at the text column's `edge` (MKC-668), a
    paragraph going on at a line's pitch."""
    first_marked = next((x.top for x in lines if _FOOTNOTE.match(x.text)), math.inf)
    drawing = [bottom for top, bottom in graphics if top < first_marked]
    if not drawing:
        return []
    below = max(drawing)
    out: list[tuple[float, str]] = []
    parts: list[_Line] = []
    for i, line in enumerate(lines):
        at_edge = abs(line.x0 - edge) <= EDGE
        if i in claimed or not at_edge or not below < line.top < first_marked:
            if parts:
                out.append((parts[0].top, join_lines(x.text for x in parts)))
            parts = []
            continue
        if parts and not _follows(parts[-1], line):
            out.append((parts[0].top, join_lines(x.text for x in parts)))
            parts = []
        parts.append(line)
    if parts:
        out.append((parts[0].top, join_lines(x.text for x in parts)))
    return [(top, clean(text)) for top, text in out if clean(text)]


def _follows(prev: _Line, line: _Line) -> bool:
    return 0 < line.top - prev.top <= PITCH * prev.size


def _line(raw: dict[str, Any]) -> _Line:
    chars = raw.get("chars") or []
    size = max((float(c["size"]) for c in chars), default=float(raw["bottom"]) - float(raw["top"]))
    return _Line(
        text=clean(str(raw["text"])), x0=float(raw["x0"]), top=float(raw["top"]), size=size
    )


def _clip(
    bbox: tuple[float, float, float, float], width: float, height: float
) -> tuple[float, float, float, float]:
    if not all(math.isfinite(v) for v in bbox):
        raise ValueError(f"the bbox {bbox} has a value that is no finite number")
    x0, top = max(0.0, bbox[0]), max(0.0, bbox[1])
    x1, bottom = min(width, bbox[2]), min(height, bbox[3])
    if x0 >= x1 or top >= bottom:
        raise ValueError(f"the bbox {bbox} does not overlap the page (0, 0, {width}, {height})")
    return x0, top, x1, bottom
