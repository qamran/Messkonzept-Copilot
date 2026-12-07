"""NEW Netz fixtures for the MKC-56 tests: a synthetic "Zulässige Messkonzepte" catalogue.

Real layout (studied 06.12.2026 on "Zulässige Messkonzepte", Stand 10.09.2025, 11 landscape
pages of 842 x 595 pt; fetched once to a scratch folder, never committed):

- Page 1 is a cover (`Zulässige` / `Messkonzepte` / `Stromnetze NEW Netz` / `Stand: ...`).
- Pages 2 to 11 hold one concept each. The first line is the heading
  `Messkonzept <n> (MK <n>):` (15.8 pt, x = 44.8 to 107.8 pt, top about 87 pt), with
  <n> = 0, 1, 2, 2a, 5, 6, 7, 8, 8a, 8b. The line below (14 pt) is the title, mostly ending in
  `(in Anlehnung an VBEW MK <x>)`; MK 6 has no VBEW reference, and on MK 8a and 8b the
  reference is its own smaller line at the right (x = 558 pt) just below the title. MK 6 to
  8b add `Nur in Absprache mit dem Netzbetreiber` (12.2 pt) under the title.
- The explanation is a right column from x = 554 pt (10.6 pt type, line pitch 12.6 pt, a
  blank line between paragraphs). On MK 6 it starts at 110 pt, beside the title. After
  `Die Energiemengen berechnen sich wie folgt:` come the printed formulas, one per line; a
  formula can wrap (after `=`, after a minus, or before the `=`), and MK 7 puts a blank line
  between its formulas. A paragraph without `=` after the formulas (a `Hinweis: ...` or a closing
  remark) is explanation again.
- The diagram fills the left two thirds: meter labels (`Z 1`, `Z 2`), `Netzanschluss`,
  `< Eigentumsgrenze`, `G`, notes. Its labels often sit level with an explanation or formula
  line, so pdfplumber's text lines merge them (`optional Bezug = Bezug Z1`).
- Page furniture: a background rectangle from y = 60.7 pt (above the heading) to 534.4 pt,
  a logo image at the bottom right (689.6, 502.2, 818.9, 520.7) and the page number at
  x = 33.5 pt, y = 512.7 pt (7.9 pt type).
- No LBS code and no licence clause is printed.

No PDF file is committed: the PDF is built by hand with `make_landscape_pdf`. The column's
explanation lines and the diagram's note are our own wording (MKC-535, decision 263); only the
layout, the titles, the formulas and the printed cues the reader matches (the heading, the VBEW
reference, the note and the formula header) follow the catalogue. Umlauts are
Latin-1 (the fixture's Helvetica uses WinAnsiEncoding); the real minus sign is written `-`.
"""

from dataclasses import dataclass, field
from typing import Any

from tests.extraction.sachsen_pdf import Box, Image, Line, Text, make_landscape_pdf

WIDTH, HEIGHT = 842.0, 595.0
SIZE = (WIDTH, HEIGHT)
HEADING_TOP = 86.4
TITLE_TOP = 105.0
NOTE_TOP = 122.4
RIGHT_X = 555.4
EXPLANATION_TOP = 160.1
PITCH = 12.6
PAGE_NUMBER_X, PAGE_NUMBER_TOP = 33.5, 512.7
NOTE = "Nur in Absprache mit dem Netzbetreiber"
FORMULA_HEADER = "Die Energiemengen berechnen sich wie folgt:"
COVER = [
    Box(0.1, 60.7, WIDTH, 534.4),
    Image(589.9, 88.7, 825.0, 123.5),
    Text(53.2, 270.2, "Zulässige", 52.6),
    Text(53.2, 333.3, "Messkonzepte", 52.6),
    Text(53.2, 424.9, "Stromnetze NEW Netz", 17.5),
    Text(53.2, 454.7, "Stand: 10.09.2025", 17.5),
]


@dataclass(frozen=True)
class Concept:
    """One concept page. `blocks` is the right column, top to bottom: each block is a list of
    printed lines; a `str` block of one line is not allowed, use a list. A block whose first
    line is `FORMULA_HEADER` is the formula block: its lines after the header are formulas,
    and a `None` line in it is a blank line. `labels` are extra diagram texts."""

    number: str
    title: str
    vbew: str | None = None  # `MK <x>` of the VBEW reference, None for none
    vbew_own_line: bool = False
    note: bool = False
    x: float = 55.2
    top: float = EXPLANATION_TOP  # the first explanation line
    blocks: list[list[str | None]] = field(default_factory=list)
    labels: list[Text] = field(default_factory=list)


def explanation_lines(concept: Concept) -> list[Text]:
    """The right column as placed: one pitch per line, one blank line between blocks."""
    out: list[Text] = []
    top = concept.top
    for block in concept.blocks:
        for line in block:
            if line is not None:
                out.append(Text(RIGHT_X, round(top, 1), line, 10.6))
            top += PITCH
        top += PITCH
    return out


def line_top(concept: Concept, text: str) -> float:
    """The top of the explanation line `text` (for labels placed level with it)."""
    return next(t.top for t in explanation_lines(concept) if t.text == text)


def diagram(x: float = 0.0) -> list[Any]:
    """The diagram every page shares: grid connection, ownership line, one meter, consumers."""
    return [
        Line(162.6 + x, 153.4, 336.6 + x, 153.4),
        Box(207.4 + x, 178.2, 306.7 + x, 208.1),
        Line(257.0 + x, 208.9, 257.0 + x, 272.6),
        Box(237.1 + x, 271.8, 277.0 + x, 301.6),
        Line(145.6 + x, 382.1, 257.0 + x, 382.1),
        Text(351.5 + x, 165.0, "Netz des Netzbetreibers", 10.6),
        Text(217.0 + x, 185.4, "Netzanschluss", 12.2),
        Text(351.5 + x, 201.5, "< Eigentumsgrenze", 10.6),
        Text(351.5 + x, 219.7, "Kundeneigenes Netz", 10.6),
        Text(103.4 + x, 279.6, "Z 1", 15.8),
        Text(130.0 + x, 281.0, "Zähler für Bezug", 12.2),
        Text(117.0 + x, 463.5, "Allgemeine Verbrauchseinrichtungen", 10.6),
        Text(117.0 + x, 479.7, "des Kunden", 10.6),
    ]


def page(concept: Concept, number: int) -> list[Any]:
    """The whole page `number` (1-based) for `concept`, with its furniture."""
    title = concept.title
    if concept.vbew and not concept.vbew_own_line:
        title = f"{title} (in Anlehnung an VBEW {concept.vbew})"
    items: list[Any] = [
        Box(0.1, 60.7, WIDTH, 534.4),  # page background, starts above the heading
        Text(concept.x, HEADING_TOP, f"Messkonzept {concept.number} (MK {concept.number}):", 15.8),
        Text(concept.x, TITLE_TOP, title, 14.0),
    ]
    if concept.vbew and concept.vbew_own_line:
        items.append(Text(558.0, 112.9, f"(in Anlehnung an VBEW {concept.vbew})", 10.6))
    if concept.note:
        items.append(Text(concept.x, NOTE_TOP, NOTE, 12.2))
    items += [*diagram(), *concept.labels, *explanation_lines(concept)]
    items += [
        Image(689.6, 502.2, 818.9, 520.7),  # logo
        Text(PAGE_NUMBER_X, PAGE_NUMBER_TOP, str(number), 7.9),
    ]
    return items


MK0 = Concept(
    "0",
    "Standardfälle ohne EEG / KWKG",
    vbew="MK Z1",
    x=107.8,
    blocks=[
        [
            "Bei neuen Anlagen baut die NEW Netz nur noch",
            "moderne Messeinrichtungen (mME) ein; jeder",
            "Zähler kommt daher als Zähler für beide",
            "Energierichtungen.",
        ],
        ["Abgerechnet wird trotzdem nur das", "Bezugszählwerk."],
    ],
)
MK1 = Concept(
    "1",
    "Volleinspeisung mit Bezug gemäß EEG / KWKG",
    vbew="MK A1",
    x=70.8,
    blocks=[
        ["Jeder Zähler kommt als Zähler für beide", "Energierichtungen."],
        [
            FORMULA_HEADER,
            "Bezug der allgemeinen Verbrauchseinrichtungen =",
            "Bezug Z1",
            "Einspeisung = Einspeisung Z2",
            "Bezug der Erzeugungsanlage = Bezug Z2",
        ],
        [
            "Hinweis:",
            "Nach einem Urteil des BGH gilt stets die",
            "Pflicht zur bilanziellen Zuordnung.",
        ],
    ],
)
MK2 = Concept(
    "2",
    "Überschusseinspeisung gemäß EEG / KWKG",
    vbew="MK A2",
    x=63.0,
    blocks=[
        ["MK 2 gilt nur, wenn diese Mengen für", "nichts anderes gebraucht werden."],
        [FORMULA_HEADER, "Bezug = Bezug Z1", "Einspeisung = Einspeisung Z1"],
    ],
)
MK2A = Concept(
    "2a",
    "Überschusseinspeisung mit Erzeugungsmessung",
    vbew="MK A3",
    blocks=[["Jeder Zähler misst beide", "Energierichtungen."]],
)
MK5 = Concept(
    "5",
    "Kaufmännisch-bilanzielle Weitergabe gemäß § 11 Abs. 2 EEG",
    vbew="MK A3",
    blocks=[
        ["MK 5 ist eine Ausnahme und gilt nur, wenn", "MK 1 nicht möglich ist."],
        [
            FORMULA_HEADER,
            "Bezug = Bezug Z1 + Erzeugung Z2 - Einspeisung Z1",
            "Einspeisung = Erzeugung Z2",
        ],
    ],
)
MK6 = Concept(
    "6",
    "Überschusseinspeisung mehrerer Energiearten",
    note=True,
    x=55.4,
    top=110.2,  # beside the title, above the note
    blocks=[
        [
            "Neue Anlagen bekommen bei der NEW Netz nur",
            "noch moderne Messeinrichtungen (mME).",
        ],
        ["MK 6 gilt für Kunden mit zwei", "Erzeugungsanlagen."],
        [
            FORMULA_HEADER,
            "Bezug = Bezug Z1",
            "Einspeisung Erzeugungsanlage 2 = Einspeisung Z2",
            "Einspeisung Erzeugungsanlage 1 = Einspeisung Z1 -",
            "Einspeisung Z2",
            "Selbstverbrauch = Erzeugung - Einspeisung",
        ],
        [
            "Damit die Anlage ihre Einspeisevergütung",
            "behält, braucht es Sensoren für die",
            "Energieflussrichtung (EnFluRi).",
        ],
    ],
    labels=[
        Text(406.3, 318.0, "Die abgebildete Skizze zeigt", 8.8),
        Text(406.3, 328.6, "nur, wie die Zähler sitzen.", 8.8),
        Text(222.5, 502.8, "Neue Anlage Bestandsanlage", 10.6),  # level with the page number
    ],
)
MK7 = Concept(
    "7",
    "Überschusseinspeisung mehrerer Erzeugungsanlagen (Erweiterungen)",
    vbew="MK B3",
    note=True,
    x=55.3,
    top=150.1,
    blocks=[
        ["MK 7 gilt, wenn eine zweite Erzeugungsanlage", "dazukommt."],
        [
            FORMULA_HEADER,
            "Bezug = Bezug Z1",
            None,
            "Einspeisung Erzeugungsanlage 1 =",
            "Z1L * Z2 / (Z2 + Z3)",
            None,
            "Einspeisung Erzeugungsanlage 2 =",
            "Z1L * Z3 / (Z2 + Z3)",
        ],
    ],
)
MK8 = Concept(
    "8",
    "Erzeugungsanlage mit Haushalt und steuerbare Verbrauchseinrichtung",
    vbew="MK C3",
    note=True,
    x=44.8,
    top=150.1,
    blocks=[
        [
            "Wärmepumpe (über Z1) und Haushalt (über Z2)",
            "brauchen je einen eigenen Vertrag.",
        ],
        [
            FORMULA_HEADER,
            "Entnahme unterbrechbare",
            "Verbrauchseinrichtung = Z1 - Z2",
            "Entnahme Haushalt = Z2",
            "Überschusseinspeisung Erzeugungsanlage = Z1",
        ],
    ],
)
MK8A = Concept(
    "8a",
    "Erzeugungsanlage mit Haushalt und steuerbaren Verbrauchseinrichtungen",
    vbew="MK C3",
    vbew_own_line=True,
    note=True,
    x=44.8,
    top=150.1,
    blocks=[
        [
            "Ladeeinrichtung (über Z1) und Haushalt",
            "(über Z2) brauchen je einen eigenen Vertrag.",
        ],
        [FORMULA_HEADER, "Entnahme Haushalt = Z2"],
    ],
)
MK8B = Concept(
    "8b",
    "Erzeugungsanlage mit Haushalt und steuerbaren Verbrauchseinrichtungen",
    vbew="MK C3",
    vbew_own_line=True,
    note=True,
    x=44.8,
    top=150.1,
    blocks=[
        [
            "Z1, Z2 und Z3 brauchen je einen eigenen",
            "Stromliefervertrag.",
        ],
        [
            FORMULA_HEADER,
            "Entnahme Ladeeinrichtung = Z1 - Z2",
            "Entnahme Wärmepumpe = Z2 - Z3",
            "Entnahme Haushalt = Z3",
            "Überschusseinspeisung Erzeugungsanlage = Z1",
        ],
    ],
)
CONCEPTS = [MK0, MK1, MK2, MK2A, MK5, MK6, MK7, MK8, MK8A, MK8B]
HINTS = ["0", "1", "2", "2a", "5", "6", "7", "8", "8a", "8b"]


def with_labels(concept: Concept) -> Concept:
    """Diagram labels level with an explanation line and with a formula line (as on the real
    pages: `optional` beside `Bezug = Bezug Z1`, a meter label beside the `Hinweis`).

    A label never overlaps another diagram text on its line (glyphs of two texts that share a
    line and an x range interleave in pdfplumber's output, which no real page shows): the
    strip from x = 470 to 545 pt, left of the right column, is free on every page."""
    labels: list[Text] = []
    for block in concept.blocks:
        lines = [x for x in block if x is not None]
        if lines and lines[0] == FORMULA_HEADER and len(lines) > 1:
            labels.append(Text(67.8, line_top(concept, lines[1]), "optional", 10.6))
            labels.append(Text(480.0, line_top(concept, lines[0]), "Z 1 Z 2", 15.8))
        elif lines:
            labels.append(Text(500.0, line_top(concept, lines[-1]), "Z 2", 12.2))
    texts = [t for t in (*diagram(), *concept.labels) if isinstance(t, Text)]
    for label in labels:
        for other in texts:
            assert not _clash(label, other), (concept.number, label.text, other.text)
    return Concept(**{**concept.__dict__, "labels": [*concept.labels, *labels]})


def _clash(a: Text, b: Text) -> bool:
    """Two texts on one line (tops within 4 pt) whose x ranges overlap (Helvetica's glyphs
    average about half the type size; 0.6 leaves a margin)."""
    a1, b1 = a.x + 0.6 * a.size * len(a.text), b.x + 0.6 * b.size * len(b.text)
    return abs(a.top - b.top) < 4 and a.x < b1 and b.x < a1


def new_netz_pages() -> list[list[Any]]:
    """The cover, then the ten concept pages (2 to 11), labels level with the right column."""
    return [COVER, *(page(with_labels(c), n) for n, c in enumerate(CONCEPTS, 2))]


def new_netz_pdf() -> bytes:
    return make_landscape_pdf(new_netz_pages(), SIZE)


def single_page_pdf(concept: Concept) -> bytes:
    """`concept` alone, as page 1."""
    return make_landscape_pdf([page(with_labels(concept), 1)], SIZE)
