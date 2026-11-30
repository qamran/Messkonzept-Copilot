"""The operator's legend (MKC-26.1, decision 90): its labels, read by code, no model call.

`extract_legend(pdf)` finds the legend page by its heading (`Bezeichnungen` in Berlin,
`Legende Komponenten` in SachsenNetze) and reads each label with the operator's wording:

- A label is a short word (`Z1`, `Zsv`, `vZ`, `SE`, `sVE`, `GW`) with a gap of at least
  `LABEL_GAP` points to the words beside it on its line, so a word in running text is none.
- Its wording is the text right of it on the same band, up to the next label (Berlin's two
  columns; SachsenNetze's label in its symbol and the wording beside it), else the text just
  under it (SachsenNetze's `sVE`). Subscripts (smaller type) are left out; the first of two
  equal labels wins.
- The legend ends at the next heading in the heading's type size (Berlin's `Messtechnik`).
- Wording that names a `Messeinrichtung`, `Messstelle` or `Zähler` is a meter, anything else
  a device. `code` is ours (a `Purpose` for a meter, a `ComponentKind` for a device) when the
  wording or the label names one, else None: such a label is reported, never guessed.
- The `LBS` line names the concept's code, not equipment, and is left out.

A document with no legend page gives an empty `Legend` whose `page` is None; `read_diagram`
then reports every label it reads as missing from the legend.
"""

import io
import math
import re
from collections.abc import Sequence
from typing import Any, Literal, get_args

import pdfplumber
from pydantic import BaseModel, ConfigDict

from mkc.extraction.cleantext import clean
from mkc.extraction.draft import ComponentKind, Purpose

HEADING = re.compile(r"^(?:Bezeichnungen|Legende(?: \w+)?)$")
LABEL = re.compile(r"^(?:[A-Z][A-Za-z0-9]{0,3}|[a-z][A-Z][A-Za-z0-9]{0,2})$")
LABEL_GAP = 5.0
"""Points between a label and its neighbours; running text has about one space (3 pt)."""
LINE_TOLERANCE = 3.0
SUBSCRIPT = 0.8
"""A word in under this share of the label's type size is a subscript (`Z` with `1;2;3;n`)."""
HEADING_SHARE = 0.9
"""A line in at least this share of the heading's size ends the legend."""
SKIPPED = frozenset({"LBS"})

Kind = Literal["meter", "device"]


class LegendEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    wording: str
    kind: Kind
    code: str | None


class Legend(BaseModel):
    """`entries` by the label as printed; `page` is None when the document has no legend."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entries: dict[str, LegendEntry] = {}
    page: int | None = None


def extract_legend(pdf: bytes) -> Legend:
    """The first legend page's labels; an empty legend when there is none."""
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        for number, page in enumerate(document.pages, 1):
            words = [_word(w) for w in page.extract_words(extra_attrs=["size"])]
            heading = _heading(words)
            if heading is None:
                continue
            entries = _entries(_below(words, heading))
            return Legend(entries=entries, page=number) if entries else Legend()
    return Legend()


# --- layout ---------------------------------------------------------------------------------


class _Word:
    __slots__ = ("bottom", "size", "text", "top", "x0", "x1")

    def __init__(self, text: str, x0: float, x1: float, top: float, bottom: float, size: float):
        self.text, self.x0, self.x1, self.top, self.bottom, self.size = (
            text, x0, x1, top, bottom, size,
        )  # fmt: skip


def _word(raw: dict[str, Any]) -> _Word:
    top, bottom = float(raw["top"]), float(raw["bottom"])
    size = float(raw.get("size") or bottom - top)
    return _Word(clean(str(raw["text"])), float(raw["x0"]), float(raw["x1"]), top, bottom, size)


def _lines(words: Sequence[_Word]) -> list[list[_Word]]:
    lines: list[list[_Word]] = []
    for word in sorted(words, key=lambda w: (w.top, w.x0)):
        if lines and abs(lines[-1][0].top - word.top) <= LINE_TOLERANCE:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w.x0) for line in lines]


def _heading(words: Sequence[_Word]) -> list[_Word] | None:
    for line in _lines(words):
        if HEADING.match(" ".join(w.text for w in line)):
            return line
    return None


def _below(words: Sequence[_Word], heading: list[_Word]) -> list[_Word]:
    """The words under the heading, up to the next line in the heading's type size."""
    bottom = max(w.bottom for w in heading)
    size = max(w.size for w in heading)
    under = [w for w in words if w.top >= bottom]
    for line in _lines(under):
        if max(w.size for w in line) >= HEADING_SHARE * size:
            return [w for w in under if w.top < line[0].top - LINE_TOLERANCE]
    return under


def _band(a: _Word, b: _Word) -> bool:
    return b.top < a.bottom and b.bottom > a.top


def _is_label(word: _Word, words: Sequence[_Word]) -> bool:
    if not LABEL.match(word.text):
        return False
    for other in words:
        if other is word or not _band(word, other) or other.size < SUBSCRIPT * word.size:
            continue
        if abs(other.x0 - word.x1) < LABEL_GAP or abs(word.x0 - other.x1) < LABEL_GAP:
            return False
    return True


def _entries(words: Sequence[_Word]) -> dict[str, LegendEntry]:
    labels = [w for w in words if _is_label(w, words)]
    text = [w for w in words if w not in labels]
    entries: dict[str, LegendEntry] = {}
    for label in sorted(labels, key=lambda w: (w.top, w.x0)):
        wording = _wording(label, labels, text)
        if not wording or label.text in SKIPPED or label.text in entries:
            continue
        kind: Kind = "meter" if _is_meter(wording) else "device"
        code = _meter_code(wording) if kind == "meter" else _device_code(label.text, wording)
        entries[label.text] = LegendEntry(wording=wording, kind=kind, code=code)
    return entries


def _wording(label: _Word, labels: Sequence[_Word], text: Sequence[_Word]) -> str:
    def sized(w: _Word) -> bool:
        return w.size >= SUBSCRIPT * label.size

    stop = min((o.x0 for o in labels if _band(label, o) and o.x0 > label.x1), default=math.inf)
    right = [w for w in text if _band(label, w) and label.x1 <= w.x0 < stop and sized(w)]
    if not right:
        reach = 6 * label.size
        right = [
            w for w in text
            if label.bottom <= w.top <= label.bottom + 3 * label.size
            and w.x1 > label.x0 - reach and w.x0 < label.x1 + reach and sized(w)
        ]  # fmt: skip
    ordered = sorted(right, key=lambda w: (round(w.top), w.x0))
    return clean(" ".join(w.text for w in ordered))


# --- kinds and codes ------------------------------------------------------------------------


def _fold(text: str) -> str:
    text = text.casefold()
    for umlaut, plain in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(umlaut, plain)
    return text


def _is_meter(wording: str) -> bool:
    folded = _fold(wording)
    return any(word in folded for word in ("messeinrichtung", "messstelle", "zaehler"))


_METER_CODES: tuple[tuple[tuple[str, ...], Purpose], ...] = (
    (("einspeisung/entnahme", "entnahme/einspeisung", "zweirichtung"), "Zweirichtung"),
    (("steuerbare verbrauchseinrichtung",), "sVE"),
    (("abzugrenz", "abgrenzung"), "Abgrenzung"),
    (("erzeugung",), "Erzeugung"),
    (("summe",), "Summenzähler"),
    (("einspeisung",), "Einspeisung"),
    (("verbraeuch", "verbrauch", "entnahme", "bezug"), "Bezug"),
)

_DEVICE_CODES: tuple[tuple[tuple[str, ...], ComponentKind], ...] = (
    (("wechselrichter",), "WR"),
    (("generator", "erzeugungsanlage"), "G"),
    (("batterie", "speicher"), "B"),
    (("steuereinheit", "steuereinrichtung", "steuerbox"), "SE"),
    (("sensor",), "S"),
    (("steuerbare verbrauchseinrichtung",), "SV"),
)


def _meter_code(wording: str) -> str | None:
    folded = _fold(wording)
    return next((code for words, code in _METER_CODES if any(w in folded for w in words)), None)


def _device_code(label: str, wording: str) -> str | None:
    if label in get_args(ComponentKind):
        return label
    folded = _fold(wording)
    return next((code for words, code in _DEVICE_CODES if any(w in folded for w in words)), None)
