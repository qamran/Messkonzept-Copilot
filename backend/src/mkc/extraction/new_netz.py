"""NEW Netz segmentation and text fields (feature 78, MKC-56, decisions 231 and 232).

NEW Netz ("Zulässige Messkonzepte", Stand 10.09.2025): landscape pages, one concept per page.
Page 1 is a cover. A concept page opens with the heading `Messkonzept <n> (MK <n>):`
(`0`, `2a`, `8b`); the concept key is <n> as printed. A body line that cites a concept is not
the first line of its page, so it opens nothing.

A region's `bbox` is `(x0, top, x1, bottom)` in PDF points, origin top left, as for Berlin
(`mkc.extraction.segment`): the words and graphics from the heading down. That leaves out the
page background (it starts above the heading) and the page furniture in the footer band (the
logo and the page number); a diagram label in that band stays in.

The text fields are read by layout, not by a model (as `mkc.extraction.text`):

- `title`: the line below the heading, in its own type size, with its VBEW reference as
  printed. On some pages the reference is its own smaller line at the right; it is joined to
  the title with one space.
- `applications`: `Nur in Absprache mit dem Netzbetreiber` first where it is printed (an
  applicability condition), then the explanation column at the right, one item per paragraph
  (a gap of more than a line's pitch ends a paragraph).
- `formulas`: after `Die Energiemengen berechnen sich wie folgt:` each paragraph with an `=`
  holds formulas; the first paragraph without one is explanation again. A formula that wraps
  (after `=` or an operator, or before its `=`) is one expression.
- `stated_lbs` and `footnotes` stay empty: NEW Netz prints no LBS code and no footnote. Every
  code is inferred later and never shown as stated.

Words, not text lines, are read, so a diagram label level with a column line never joins it.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import pdfplumber

from mkc.extraction.cleantext import clean, join_lines

if TYPE_CHECKING:
    # `segment` imports this module for `SEGMENTERS`; `text` imports `segment`. So the
    # classes are imported at call time.
    from mkc.extraction.draft import Formula
    from mkc.extraction.segment import ConceptRegion
    from mkc.extraction.text import TextFields

# Words whose tops differ by at most this many points are on one line (as for Berlin).
LINE_TOLERANCE = 3.0
# Two words of one type size differ by at most this many points.
SIZE_TOLERANCE = 0.5
# The next line of a paragraph starts within this many type sizes (as in `text.PITCH`).
PITCH = 1.6
# Content that starts at or below this share of the page height is footer (499.8 pt of 595,
# 10.09.2025 edition: the logo starts at 502.2 pt and the page number at 512.7 pt, the
# consumer labels end at about 490 pt).
FOOTER_BAND = 0.84
# The explanation column starts right of this share of the page width (547.3 pt of 842; the
# column starts at 554 pt, diagram labels end before it).
COLUMN = 0.65
HEADING = re.compile(r"Messkonzept (\d{1,2}[a-z]?) \(MK (\d{1,2}[a-z]?)\):")
VBEW = re.compile(r"\(in Anlehnung an VBEW [^()]*\)")
NOTE = re.compile(r"Nur in Absprache mit dem Netzbetreiber\.?")
FORMULA_HEADER = re.compile(r"Die Energiemengen berechnen sich wie folgt:?")
# A formula line that ends in one of these goes on in the next line (the minus also as an en
# dash and as the minus sign the real PDF may print).
OPEN_END = ("=", "+", "-", "\u2013", "\u2212", "*", "/", "(")


def segment_new_netz(pdf: bytes) -> list[ConceptRegion]:
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        regions = (_page(number, page) for number, page in enumerate(document.pages, 1))
        return [r for r in regions if r is not None]


def _lines(words: list[Any]) -> list[list[Any]]:
    """Words grouped into lines, top to bottom, each line left to right."""
    lines: list[list[Any]] = []
    for w in sorted(words, key=lambda w: (float(w["top"]), float(w["x0"]))):
        if lines and float(w["top"]) - float(lines[-1][0]["top"]) <= LINE_TOLERANCE:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: float(w["x0"])) for line in lines]


def _text(words: list[Any]) -> str:
    return clean(" ".join(str(w["text"]) for w in words))


def _heading(lines: list[list[Any]]) -> str | None:
    """The concept number when the first line is the heading, else None."""
    if not lines:
        return None
    match = HEADING.match(_text(lines[0]))
    if match is None or match.group(1) != match.group(2):
        return None
    return match.group(1)


def _page(number: int, page: Any) -> ConceptRegion | None:
    from mkc.extraction.segment import ConceptRegion

    footer = float(page.height) * FOOTER_BAND
    words = [w for w in page.extract_words() if not _page_number(w, footer)]
    lines = _lines(words)
    hint = _heading(lines)
    if hint is None:
        return None
    top = float(lines[0][0]["top"])
    graphics = [
        o
        for o in (*page.rects, *page.lines, *page.curves, *page.images)
        if top - LINE_TOLERANCE <= float(o["top"]) < footer
    ]
    content = [*words, *graphics]
    bbox = (
        round(min(float(o["x0"]) for o in content), 2),
        round(min(float(o["top"]) for o in content), 2),
        round(max(float(o["x1"]) for o in content), 2),
        round(max(float(o["bottom"]) for o in content), 2),
    )
    return ConceptRegion(page=number, bbox=bbox, number_hint=hint)


def _page_number(word: Any, footer: float) -> bool:
    return float(word["top"]) >= footer and str(word["text"]).isdigit()


@dataclass(frozen=True)
class NewNetzText:
    """The text fields of one NEW Netz concept; `formulas` are the fields' printed formulas."""

    fields: TextFields

    @property
    def formulas(self) -> list[Formula]:
        return self.fields.formulas


def read_new_netz(pdf: bytes, region: ConceptRegion) -> NewNetzText:
    """The text fields and printed formulas of `region`; only words inside its bbox count."""
    return NewNetzText(fields=read_new_netz_page(pdf, region.page, region.bbox))


def read_new_netz_page(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float] | None = None
) -> TextFields:
    """The text fields of `page` (1-based) inside `bbox`, or of the whole page without one
    (the `extract_text` item tool's reader for `new-netz`)."""
    from mkc.extraction.text import PageNotFound, TextFields, _clip

    with pdfplumber.open(io.BytesIO(pdf)) as document:
        if not 1 <= page <= len(document.pages):
            raise PageNotFound(f"page {page} is not in the document ({len(document.pages)} pages)")
        view = document.pages[page - 1]
        width = float(view.width)
        if bbox is not None:
            view = view.crop(_clip(bbox, width, float(view.height)))
        words = [w for w in view.extract_words(extra_attrs=["size"]) if clean(str(w["text"]))]
    title, note, column = _parts(words, width * COLUMN)
    applications, formulas = _column(column)
    return TextFields(
        title=title,
        applications=[*note, *applications],
        footnotes=[],
        stated_lbs=[],
        formulas=formulas,
    )


def _parts(words: list[Any], column_x: float) -> tuple[str, list[str], list[list[Any]]]:
    """The title, the note (as a list of none or one) and the column's lines."""
    lines = _lines(words)
    if _heading(lines) is not None:
        heading = {id(w) for w in lines[0]}
        words = [w for w in words if id(w) not in heading]
    left = sorted(
        (w for w in words if float(w["x0"]) < column_x),
        key=lambda w: (float(w["top"]), float(w["x0"])),
    )
    title_words: list[Any] = []
    if left:
        first = left[0]
        title_words = [
            w
            for w in words
            if abs(float(w["top"]) - float(first["top"])) <= LINE_TOLERANCE
            and abs(float(w["size"]) - float(first["size"])) <= SIZE_TOLERANCE
        ]
    taken = {id(w) for w in title_words}
    title = _text(sorted(title_words, key=lambda w: float(w["x0"])))
    # A diagram label can share the note's line (MK 6), so the note is searched, not matched.
    notes = [
        found.group(0)
        for line in _lines([w for w in left if id(w) not in taken])
        if (found := NOTE.search(_text(line)))
    ]
    column: list[list[Any]] = []
    for line in _lines([w for w in words if float(w["x0"]) >= column_x and id(w) not in taken]):
        if VBEW.fullmatch(_text(line)) and "VBEW" not in title:
            title = f"{title} {_text(line)}"
        else:
            column.append(line)
    return title, notes[:1], column


def _paragraphs(lines: list[list[Any]]) -> list[list[str]]:
    out: list[list[str]] = []
    previous: list[Any] | None = None
    for line in lines:
        size = max(float(w["size"]) for w in line)
        if previous is None or float(line[0]["top"]) - float(previous[0]["top"]) > PITCH * size:
            out.append([])
        out[-1].append(_text(line))
        previous = line
    return out


def _column(lines: list[list[Any]]) -> tuple[list[str], list[Formula]]:
    """The explanation paragraphs and the printed formulas of the column."""
    from mkc.extraction.draft import Formula

    applications: list[str] = []
    expressions: list[str] = []
    in_block = False
    for paragraph in _paragraphs(lines):
        if FORMULA_HEADER.fullmatch(paragraph[0]):
            in_block = True
            paragraph = paragraph[1:]
            if not paragraph:
                continue
        if in_block and any("=" in line for line in paragraph):
            expressions += _formulas(paragraph)
            continue
        in_block = False
        applications.append(join_lines(paragraph))
    return applications, [Formula(expression=e, provenance="printed") for e in expressions]


def _formulas(lines: list[str]) -> list[str]:
    """One paragraph's lines as formulas: a line goes on the formula before it while that one
    is open (no `=` yet, or it ends in an operator). A paragraph starts a new formula."""
    out: list[str] = []
    for line in lines:
        if out and ("=" not in out[-1] or out[-1].endswith(OPEN_END)):
            out[-1] = f"{out[-1]} {line}"
        else:
            out.append(line)
    return out
