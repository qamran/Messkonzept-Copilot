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
- `mkc.extraction.validate.band_errors(draft: MesskonzeptDraft, printed: set[str])
  -> list[dict]`: one error `band_not_printed` (field `band`) per distinct
  `meters[].types[].band` that is none of `printed`, compared with whitespace ignored.
  `printed` is the bands of the meter-tech rows whose `concepts` hold the item's concept key.
- `validate_draft` runs it: a band the document's meter-tech tables do not print for the
  concept is an error of the report.
"""

from typing import Any

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.extraction.diagrams import PV_PAGE, bench, clean, vision_model
from tests.extraction.synthetic import METER_BANDS, lbs_table_pdf, meter_tech_pdf
from tests.extraction.validation import (
    Z1,
    Z2,
    document,
    draft,
    errors,
    lbs_bullet,
    naming,
    rationale_reply,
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


# --- validate: a band the catalogue does not print is an error --------------------------------


def _draft(*bands: str) -> Any:
    from mkc.extraction.draft import MesskonzeptDraft

    body = draft("0" * 64, meters=[_with_types(Z1, *bands), Z2])
    return MesskonzeptDraft.model_validate(body)


def test_an_invented_band_is_an_error() -> None:
    from mkc.extraction.validate import band_errors

    found = band_errors(_draft(BANDS[0], INVENTED), set(BANDS))
    assert [f["code"] for f in found] == [BAND_NOT_PRINTED], found
    assert found[0]["band"] == INVENTED


def test_printed_bands_pass_with_spacing_ignored() -> None:
    from mkc.extraction.validate import band_errors

    assert band_errors(_draft(*BANDS), set(BANDS)) == []
    assert band_errors(_draft(">30 bis 55 kVA", "bis  30 kVA"), set(BANDS)) == []


def test_a_draft_without_types_has_no_band_error() -> None:
    from mkc.extraction.validate import band_errors

    assert band_errors(_draft(), set()) == []


def test_validate_draft_reports_a_band_the_document_does_not_print(engine: Engine) -> None:
    """Through the registry: the bench document prints no meter-tech table, so a drafted band
    is printed nowhere for concept 3."""
    clean(engine)
    db: sessionmaker[Session] = sessionmaker(engine)
    b = bench(db, vision_model(rationale_reply()), document(pv_extra=[lbs_bullet()]))
    body = draft(b.digest, meters=[_with_types(Z1, INVENTED), Z2])
    result = b.call(b.item_env(PV_PAGE), "validate_draft", draft=body)
    assert naming(errors(result), BAND_NOT_PRINTED, INVENTED), result.data
