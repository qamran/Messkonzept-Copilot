"""MKC-655 fault 2: band labels are invented when a concept's meter table is copied.

Seen in Berlin production run 3 (edition `4e12c90f`, 10.12.2026): pages 4 and 5 print the
meter types per power band in kVA (`bis 30 kVA`, `> 30 bis 55 kVA`, `> 55 kVA`), but the
drafts' `meters[].types[].band` carried bands the catalogue does not print. Cause in code:
`extract_tables(pdf, "meter_tech")` finds the kVA header row and drops it, so a row hands
the model its cells without the bands they belong to.

Pinned interfaces:

- `mkc.extraction.tables.Row` gets `bands: list[str]`: for a `meter_tech` row the power-band
  headings as printed, left to right, one per cell (`len(bands) == len(cells)`); `[]` for an
  `lbs` row. `Row.model_dump()` carries it, so the `extract_tables` tool result does too.
  (`operations.TABLES_VERSION` must rise, since the cached rows change.)
- `mkc.extraction.validate.band_warnings(draft: MesskonzeptDraft, printed: set[str])
  -> list[dict]`: one warning `band_not_printed` (field `band`) per distinct
  `meters[].types[].band` that is none of `printed`, compared with whitespace ignored.
  `printed` is the bands of the meter-tech rows whose `concepts` hold the item's concept
  key. With `printed` empty it finds nothing: a document whose meter tables `extract_tables`
  does not read (NEW Netz, SachsenNetze print kW and A bands in other layouts) can't be
  judged, so their drafts are not flagged.
- `validate_draft` (and so the queue's `check_draft`) runs it. A warning, not an error: it
  flags the band for the reviewer and does not make the report invalid.
"""

from typing import Any

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.extraction.conftest import A4, Box, Text, layout_pdf, ruled_table
from tests.extraction.diagrams import (
    LEGEND,
    PAGES,
    PLAIN_PAGE,
    PV_PAGE,
    TWO_WR_PAGE,
    bench,
    clean,
    concept_page,
    legend_page,
    vision_model,
)
from tests.extraction.synthetic import METER_BANDS, METER_WIDTHS, lbs_table_pdf, meter_tech_pdf
from tests.extraction.validation import (
    Z1,
    Z2,
    codes_of,
    document,
    draft,
    errors,
    lbs_bullet,
    naming,
    rationale_reply,
    warnings,
)

BANDS = [band[0] for band in METER_BANDS[1:]]  # bis 30 kVA, > 30 bis 55 kVA, > 55 kVA
BAND_NOT_PRINTED = "band_not_printed"
INVENTED = "<= 100 kW"  # the kind of band the drafts carried


def _with_types(meter: dict[str, Any], *bands: str) -> dict[str, Any]:
    return {**meter, "types": [{"band": band, "type": "2RZ 60 A"} for band in bands]}


# --- extract_tables hands the model the printed bands ---------------------------------------


def test_meter_tech_rows_carry_the_printed_bands() -> None:
    from mkc.extraction.tables import extract_tables

    rows = extract_tables(meter_tech_pdf(), "meter_tech")
    assert rows, "the synthetic page has two meter-tech tables"
    for row in rows:
        dumped = row.model_dump()
        assert dumped.get("bands") == BANDS, dumped
        assert len(dumped["bands"]) == len(dumped["cells"])


def test_lbs_rows_have_no_bands() -> None:
    from mkc.extraction.tables import extract_tables

    rows = extract_tables(lbs_table_pdf(), "lbs")
    assert rows
    assert all(row.model_dump().get("bands") == [] for row in rows)


# --- validate: a band the catalogue does not print is flagged --------------------------------


def _draft(*bands: str) -> Any:
    from mkc.extraction.draft import MesskonzeptDraft

    body = draft("0" * 64, meters=[_with_types(Z1, *bands), Z2])
    return MesskonzeptDraft.model_validate(body)


def test_an_invented_band_is_flagged() -> None:
    from mkc.extraction.validate import band_warnings

    found = band_warnings(_draft(BANDS[0], INVENTED), set(BANDS))
    assert [f["code"] for f in found] == [BAND_NOT_PRINTED], found
    assert found[0]["band"] == INVENTED


def test_printed_bands_pass_with_spacing_ignored() -> None:
    from mkc.extraction.validate import band_warnings

    assert band_warnings(_draft(*BANDS), set(BANDS)) == []
    assert band_warnings(_draft(">30 bis 55 kVA", "bis  30 kVA"), set(BANDS)) == []


def test_nothing_is_flagged_without_printed_bands() -> None:
    """No meter-tech row for the concept: nothing to judge the bands against."""
    from mkc.extraction.validate import band_warnings

    assert band_warnings(_draft(INVENTED), set()) == []
    assert band_warnings(_draft(), set(BANDS)) == []


# --- validate_draft, through the registry ----------------------------------------------------


def _document_with_meter_table() -> bytes:
    """`validation.document()` (cover, legend, concepts 3, 12, 3.3) with a sixth page: a
    Berlin meter-tech table (`synthetic.meter_tech_pdf`'s layout) with a row for concept 3."""
    pages: list[list[Any]] = [
        [Text(72, 72, "Netz Musterstadt GmbH Messkonzepte", 14)],
        legend_page(LEGEND),
    ]
    for page in (PV_PAGE, PLAIN_PAGE, TWO_WR_PAGE):
        number, title, diagram, notes = PAGES[page]
        extra = [lbs_bullet()] if page == PV_PAGE else []
        pages.append(concept_page(number, title, diagram, notes, extra))
    head, below = ruled_table(57, 120, (80.0, 309.0), [[["Messkonzept"], ["Bezugsmessung (Z1)"]]])
    row = [["3 / 3.2"], ["2RZ 60 A"], ["2RZ 100A"], ["ME (Wandler)"]]
    table, _ = ruled_table(57, below, METER_WIDTHS, [METER_BANDS, row])
    items: list[Text | Box] = [*head, *table]
    pages.append(items)
    return layout_pdf(pages, A4)


def _validate(engine: Engine, pdf: bytes, *bands: str) -> Any:
    clean(engine)
    db: sessionmaker[Session] = sessionmaker(engine)
    b = bench(db, vision_model(rationale_reply()), pdf)
    body = draft(b.digest, meters=[_with_types(Z1, *bands), Z2])
    return b.call(b.item_env(PV_PAGE), "validate_draft", draft=body)


def test_validate_draft_flags_a_band_the_concept_table_does_not_print(engine: Engine) -> None:
    result = _validate(engine, _document_with_meter_table(), BANDS[0], INVENTED)
    assert naming(warnings(result), BAND_NOT_PRINTED, INVENTED), result.data
    assert not naming(warnings(result), BAND_NOT_PRINTED, BANDS[0]), result.data
    assert BAND_NOT_PRINTED not in codes_of(errors(result)), "a warning, not an error"


def test_validate_draft_leaves_bands_alone_without_a_meter_table(engine: Engine) -> None:
    """Guard: a document with no meter-tech table (other operators' layouts) is not flagged."""
    result = _validate(engine, document(pv_extra=[lbs_bullet()]), INVENTED)
    assert BAND_NOT_PRINTED not in codes_of(warnings(result) + errors(result)), result.data
