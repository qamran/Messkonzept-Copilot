"""MKC-28: the coordinator's answers Q2 to Q4 and the SachsenNetze subscript labels.

- Q2: a label the legend knows but the region does not print (`Z3` on concept 3) is an error.
- Q3: only the LBS table row of the item's own concept number counts as printed.
- Q4: two meters at the grid connection are a warning; no root stays an error.
- SachsenNetze prints the digit of `Z1` as a subscript on a line of its own
  (`Z - Zweirichtungszaehler` over `1`); the label counts as printed.
- A cycle of `upstream` links that never reaches the grid is an error.
- Berlin prints two codes as alternatives on many pages (`mit` / `ohne gemessene Erzeugung`):
  rule (d) warns only when the topology fits none of the stated codes.
- A component kind the legend has no label for (Berlin's unlabelled inverter) can't be checked
  against a printed label: when no word names it either, it is a warning, not an error.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.tools import ToolResult
from tests.extraction.conftest import A4, Text, layout_pdf
from tests.extraction.diagrams import (
    LEGEND,
    PAGES,
    PLAIN_PAGE,
    PV_PAGE,
    bench,
    clean,
    concept_page,
    vision_model,
)
from tests.extraction.diagrams import legend_page as legend_items
from tests.extraction.validation import (
    CODE,
    LABEL_MISSING,
    LBS_NOT_PRINTED,
    PRINTED,
    ROOTS,
    Z1,
    Z2,
    codes_of,
    document,
    draft,
    errors,
    lbs,
    lbs_bullet,
    meter,
    naming,
    rationale_reply,
    warnings,
)


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def validate(db: sessionmaker[Session], pdf: bytes, **changes: Any) -> ToolResult:
    b = bench(db, vision_model(rationale_reply()), pdf)
    body = draft(b.digest)
    body.update(changes)
    return b.call(b.item_env(PV_PAGE), "validate_draft", draft=body)


PRINTED_PDF = document(pv_extra=[lbs_bullet()])


def test_a_legend_label_the_region_does_not_print_is_an_error(db: sessionmaker[Session]) -> None:
    """Q2: `Z3` is in the legend, concept 3's page does not print it."""
    z3 = meter("Z3", "Abgrenzung", ["Bezug"], "Z1")
    result = validate(db, PRINTED_PDF, meters=[Z1, Z2, z3])
    assert naming(errors(result), LABEL_MISSING, "Z3"), result.data


def test_a_table_row_of_another_concept_does_not_count(db: sessionmaker[Session]) -> None:
    """Q3: the table prints the code only for concept 12."""
    pdf = document(table=[("12", PRINTED, "Erzeugung mit getrennt gemessener Erzeugung")])
    result = validate(db, pdf)
    assert naming(errors(result), LBS_NOT_PRINTED, CODE), result.data


def test_two_roots_are_a_warning(db: sessionmaker[Session]) -> None:
    """Q4: a review flag, not an error."""
    z2 = meter("Z2", "Erzeugung", ["Einspeisung"], None)
    result = validate(db, PRINTED_PDF, meters=[Z1, z2], components=[])
    assert ROOTS in codes_of(warnings(result)), result.data
    assert ROOTS not in codes_of(errors(result)), result.data


def test_a_cycle_below_the_root_is_an_error(db: sessionmaker[Session]) -> None:
    z2 = meter("Z2", "Erzeugung", ["Einspeisung"], "Z2")
    result = validate(db, PRINTED_PDF, meters=[Z1, z2], components=[])
    assert naming(errors(result), "upstream_cycle", "Z2"), result.data


def subscript_pdf() -> bytes:
    """Concept 3 with no diagram labels; the requirement list prints `Z` with the subscript
    `1` right after it, 5 pt lower, in smaller type (as SachsenNetze does)."""
    number, title, _, notes = PAGES[PV_PAGE]
    page = concept_page(number, title, ["Verteilungsnetz"], notes, [lbs_bullet()])
    page += [
        Text(72, 600, "Anforderung:", 12),
        Text(72, 615, "Z - Zweirichtungszaehler", 12),
        Text(72 + 0.611 * 12 + 0.2, 620.3, "1", 8),
    ]
    cover = [Text(72, 72, "Netz Musterstadt GmbH Messkonzepte", 14)]
    return layout_pdf([cover, legend_items(LEGEND), page], A4)


def test_a_subscript_digit_completes_the_label(db: sessionmaker[Session]) -> None:
    result = validate(db, subscript_pdf(), components=[])
    assert not naming(errors(result), LABEL_MISSING, "Z1"), result.data
    assert naming(errors(result), LABEL_MISSING, "Z2"), "only Z1 is printed"


ALTERNATIVE = "9992000000042"  # Erzeugung ohne getrennt gemessene Erzeugung: no level-2 meter


def test_a_topology_that_fits_one_of_two_stated_codes_draws_no_warning(
    db: sessionmaker[Session],
) -> None:
    pdf = document(
        pv_extra=[lbs_bullet(), lbs_bullet("9992 00000 004 2", "ohne Erzeugungszaehler")]
    )
    codes = [lbs(), lbs(ALTERNATIVE, condition="ohne Erzeugungszaehler")]
    result = validate(db, pdf, lbs=codes)
    assert errors(result) == [], result.data
    assert "topology_lbs_mismatch" not in codes_of(warnings(result)), result.data


def test_an_inverter_no_text_names_is_a_warning(db: sessionmaker[Session]) -> None:
    """Concept 12 (p. 4) neither prints nor names an inverter; the legend has no label for it."""
    b = bench(db, vision_model(rationale_reply()), PRINTED_PDF)
    body = draft(b.digest, meters=[Z1], components=[{"kind": "WR", "attached_to": "Z1"}])
    result = b.call(b.item_env(PLAIN_PAGE), "validate_draft", draft=body)
    assert not naming(errors(result), LABEL_MISSING, "WR"), result.data
    assert naming(warnings(result), "component_unnamed", "WR"), result.data
