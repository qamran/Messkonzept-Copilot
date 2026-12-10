"""MKC-668 (issue #668, MKC-667.1): the note rule of decision 308 takes no drawing caption and
no label fragments as a footnote.

Found by the review of PR #662 on the Berlin edition `4e12c90f` (code only, no model call):
page 25 (concept 6.1, gold `footnotes: []`) returned the drawing's caption "Messeinrichtungen
der Anschlussnutzer (beliefert über ...)" as a note, and page 33 its overlapping label
fragments. Both regions print no `*n)` line, so every line below the lowest graphic became a
note. On the real page the caption is set in a smaller type and centred under the drawing, the
fragments start inside it; the notes and footnotes start at the text column's left edge, as
the title does.

Pinned interface (module `mkc.extraction.text`, unchanged signatures): `read_page(pdf, page,
bbox).footnotes`. The layouts are synthetic, shaped like those pages; no PDF is committed.
"""

from tests.extraction.conftest import Box, Text, layout_pdf
from tests.extraction.synthetic import CONCEPT_BBOX, CONCEPT_LINES

BODY = [(top, main, side) for top, main, side in CONCEPT_LINES if top < 700]
"""Concept 4.4's lines without its `*n)` footnotes: a region with no marked footnote."""

CAPTION = [
    Text(170, 452, "Messeinrichtungen der Anschlussnutzer", 8),
    Text(140, 462, "(beliefert über Kundenanlagenbetreiber oder Lieferanten)", 8),
]
"""A drawing's caption, centred under the frame in a smaller type (page 25's shape)."""

FRAGMENTS = [
    Text(120, 452, "V ed re bs r a", 10),
    Text(152, 452, "un cs hc sh", 10),
    Text(172, 452, "elu ins r ic h", 10),
    Text(146, 465, "A", 10),
    Text(184, 465, "s n e", 10),
]
"""Overlapping label fragments under the frame (page 33's shape)."""

MARGIN_NOTE = (
    "*1 Stromnetz Berlin empfiehlt für den Anschluss von steckerfertigen Erzeugungsanlagen"
    " die Verwendung von Energiesteckdosen"
)


def _page(*extra: Text) -> bytes:
    items: list[Text | Box] = []
    for top, main, side in BODY:
        items.append(Text(72, top, main, 10))
        if side:
            items.append(Text(461, top, side, 8))
    items.append(Box(150, 290, 400, 440))  # the diagram's frame
    items += extra
    return layout_pdf([items])


def _footnotes(pdf: bytes) -> list[str]:
    from mkc.extraction.text import read_page

    return read_page(pdf, 1, CONCEPT_BBOX).footnotes


def test_a_caption_under_the_drawing_is_no_footnote() -> None:
    assert _footnotes(_page(*CAPTION)) == []


def test_label_fragments_under_the_drawing_are_no_footnote() -> None:
    assert _footnotes(_page(*FRAGMENTS)) == []


def test_a_caption_above_a_note_leaves_only_the_note() -> None:
    first = "Die Beladung des Speichers erfolgt ausschließlich aus der Erzeugungsanlage."
    second = "Die Entladung erfolgt ausschließlich in die Kundenanlage."
    note = [Text(72, 486, first, 10), Text(72, 500, second, 10)]
    assert _footnotes(_page(*CAPTION, *note)) == [f"{first} {second}"]


def test_a_note_at_the_text_edge_with_no_marked_footnote_stays() -> None:
    """Guard (page 30's shape): a note that starts at the text column's edge is kept, also
    when the region prints no `*n)` line."""
    lines = [
        Text(72, 452, "*1 Stromnetz Berlin empfiehlt für den Anschluss von steckerfertigen", 10),
        Text(72, 464, "Erzeugungsanlagen die Verwendung von Energiesteckdosen", 10),
    ]
    assert _footnotes(_page(*lines)) == [MARGIN_NOTE]
