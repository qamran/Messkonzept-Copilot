"""MKC-655 fault 1: the unnumbered note printed under a concept's diagram is missed.

Seen in Berlin production run 3 (edition `4e12c90f`, 10.12.2026): a concept page prints a
note right under its diagram, without a `*n)` marker. `extract_text` keeps only `*n)` lines
as footnotes, so the model never sees the note and the draft leaves it out.

Pinned interface (module `mkc.extraction.text`, unchanged signatures):

    read_page(pdf, page, bbox) -> TextFields
    extract_text(pdf, region) -> TextFields

- `TextFields.footnotes` also holds each unnumbered note paragraph printed below the diagram,
  verbatim, as its own entry, with no marker added (the gold rule of `gold_draft.v2`: one
  entry per marked footnote, one per unmarked note paragraph). A note that wraps is joined
  with one space, as a footnote is.
- Entries come in page order (top to bottom): a note above the `*1)` footnotes comes first.
- Diagram labels (`Verteilungsnetz`, `Z 1`, `G`, `*1` without a bracket), the title, the
  `Anwendung:` bullets and the sidebar are still no footnote.
"""

from tests.extraction.conftest import Box, Text, layout_pdf
from tests.extraction.synthetic import APPLICATIONS, CONCEPT_BBOX, CONCEPT_LINES, FOOTNOTES, TITLE

NOTE_LINES = [
    (452, "Die Messeinrichtung Z 3 entfällt, wenn alle Verbrauchsgeräte hinter Z 2"),
    (464, "angeschlossen sind."),
]
NOTE = "Die Messeinrichtung Z 3 entfällt, wenn alle Verbrauchsgeräte hinter Z 2 angeschlossen sind."


def note_page_pdf() -> bytes:
    """Concept 4.4 in the real layout (`synthetic.CONCEPT_LINES`), its diagram frame from 290
    to 440 pt, and an unnumbered two-line note right under the frame, above the footnotes."""
    items: list[Text | Box] = []
    for top, main, side in CONCEPT_LINES:
        items.append(Text(72, top, main, 10))
        if side:
            items.append(Text(461, top, side, 8))
    items.append(Box(150, 290, 400, 440))  # the diagram's frame
    items += [Text(72, top, text, 10) for top, text in NOTE_LINES]
    return layout_pdf([items])


def test_the_note_under_the_diagram_is_a_footnote() -> None:
    from mkc.extraction.text import read_page

    fields = read_page(note_page_pdf(), 1, CONCEPT_BBOX)
    assert NOTE in fields.footnotes, fields.footnotes


def test_the_note_comes_in_page_order_and_nothing_else_joins_it() -> None:
    """Exactly the note, then the two numbered footnotes as before: no diagram label, no
    title or bullet line, no sidebar word becomes a footnote."""
    from mkc.extraction.text import read_page

    fields = read_page(note_page_pdf(), 1, CONCEPT_BBOX)
    assert fields.footnotes == [NOTE, *FOOTNOTES], fields.footnotes


def test_the_other_fields_stay_as_they_were() -> None:
    from mkc.extraction.text import read_page

    fields = read_page(note_page_pdf(), 1, CONCEPT_BBOX)
    assert fields.title == TITLE
    assert fields.applications == APPLICATIONS
    assert [s.code for s in fields.stated_lbs] == ["9992000000183", "9992000000175"]
