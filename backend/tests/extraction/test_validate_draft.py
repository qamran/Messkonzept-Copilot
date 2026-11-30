"""MKC-28 (feature 38, design 8.1; coordinator ruling 1): `validate_draft` checks a draft.

`validate_draft(draft) -> ValidationReport(errors, warnings)` as an item tool, through the
real registry with a `DocumentOps` (it reads the item's region text, the document's legend
and LBS table by the item's document hash). The rules, one test each (names in
`tests/extraction/validation.py`):

- (a) the schema: a draft that is no `MesskonzeptDraft` is `invalid_args` or a `schema` error;
- (b) a meter label or a component the region text (and the legend) don't back is an error;
- (c) a `stated` code must be a valid code (check digit, a structure of the Codeliste) and be
  printed in the text or the LBS table, spaces ignored; otherwise an error;
- (d) a topology that does not fit the stated code's object composition is a warning;
- (e) a dangling `upstream` or `attached_to`, and a topology without a root, are errors;
- ruling 5: the text names a Summenzähler and the draft has none: a warning.

A stated code means no inference, so these tests make no model call (the model is unused).
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.tools import ToolResult
from tests.extraction.diagrams import PLAIN_PAGE, PV_PAGE, Bench, bench, clean, vision_model
from tests.extraction.validation import (
    BAD_DIGIT_PRINTED,
    CODE,
    DANGLING_ATTACHED,
    DANGLING_UPSTREAM,
    G_ON_Z2,
    LABEL_MISSING,
    LBS_INVALID,
    LBS_NOT_PRINTED,
    NOT_IN_CODELISTE,
    OTHER_VALID,
    ROOTS,
    SCHEMA,
    SHIFTED,
    SUM_MISSING,
    TABLE_ROW,
    TOPOLOGY,
    WR_ON_Z2,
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


def validate(
    db: sessionmaker[Session],
    pdf: bytes,
    page: int = PV_PAGE,
    **changes: Any,
) -> tuple[Bench, ToolResult]:
    """`validate_draft` in an item of `page`, on concept 3's draft with `changes`."""
    b = bench(db, vision_model(rationale_reply()), pdf)
    body = draft(b.digest)
    body.update(changes)
    result = b.call(b.item_env(page), "validate_draft", draft=body)
    return b, result


PRINTED_PDF = document(pv_extra=[lbs_bullet()])


# --- the baseline ----------------------------------------------------------------------------


def test_a_correct_draft_has_no_errors_and_no_warnings(db: sessionmaker[Session]) -> None:
    b, result = validate(db, PRINTED_PDF)
    assert errors(result) == [] and warnings(result) == [], result.data
    assert b.traces == [], "a stated code needs no inference, so no model call"


def test_validate_draft_has_no_side_effect_and_takes_only_the_draft() -> None:
    """Guard (green): the tool stays an item tool with `{draft}`; `infer_lbs` is no tool."""
    from mkc.harness.registry import default_registry

    registry = default_registry()
    specs = {t.name: t for t in registry.for_context("item")}
    assert list(specs) == [
        "extract_text", "extract_tables", "render_region",
        "read_diagram", "validate_draft", "save_draft",
    ]  # fmt: skip
    tool = specs["validate_draft"]
    assert tool.side_effect is False
    assert set(tool.args_model.model_fields) == {"draft"}
    assert "infer_lbs" not in {t.name for t in registry.for_context("run")}


# --- (a) the schema --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [{"meters": []}, {"status": "approved"}, {"source": {"document": "x", "page": 0}}],
    ids=["no-meters", "approval-field", "page-0"],
)
def test_a_draft_that_breaks_the_schema_is_refused(
    db: sessionmaker[Session], change: dict[str, Any]
) -> None:
    _, result = validate(db, PRINTED_PDF, **change)
    if result.ok:
        assert SCHEMA in codes_of(errors(result)), result.data
    else:
        assert result.error is not None and result.error.code == "invalid_args", result


# --- (b) labels in the diagram vs the text ---------------------------------------------------


def test_diagram_label_missing_from_text_is_error(db: sessionmaker[Session]) -> None:
    """`Y4` is printed nowhere on the page and is no legend label (no suffix rule rescues it)."""
    y4 = meter("Y4", "Abgrenzung", ["Bezug"], "Z1")
    _, result = validate(db, PRINTED_PDF, meters=[Z1, Z2, y4])
    assert naming(errors(result), LABEL_MISSING, "Y4"), result.data
    assert not naming(errors(result), LABEL_MISSING, '"Z1"'), "Z 1 is printed (spaced)"


def test_a_label_printed_on_another_page_only_is_an_error(db: sessionmaker[Session]) -> None:
    """Concept 12 (p. 4) prints only `Z 1`: the draft's `Z2` is not backed by its region."""
    _, result = validate(db, PRINTED_PDF, page=PLAIN_PAGE)
    assert naming(errors(result), LABEL_MISSING, "Z2"), result.data


def test_a_component_the_text_does_not_name_is_an_error(db: sessionmaker[Session]) -> None:
    """Assumption 4: a component's kind is its label. `SE` is in the legend, but the page
    neither prints `SE` nor names a Steuereinheit."""
    se = {"kind": "SE", "attached_to": "Z1"}
    _, result = validate(db, PRINTED_PDF, components=[G_ON_Z2, WR_ON_Z2, se])
    assert naming(errors(result), LABEL_MISSING, "SE"), result.data


def test_the_inverter_named_in_its_footnote_is_backed(db: sessionmaker[Session]) -> None:
    """The inverter has no letter; footnote `*2)` names "Wechselrichter" (MKC-26)."""
    _, result = validate(db, PRINTED_PDF)
    assert not naming(errors(result), LABEL_MISSING, "WR"), result.data


# --- (c) stated LBS vs the text and the table --------------------------------------------------


def test_stated_lbs_not_in_table_is_error(db: sessionmaker[Session]) -> None:
    """Wave 4: the page prints `9992 00000 013 3`, the draft states the shifted 9992000000013."""
    _, result = validate(db, PRINTED_PDF, lbs=[lbs(SHIFTED)])
    assert naming(errors(result), LBS_NOT_PRINTED, SHIFTED), result.data


def test_a_valid_code_printed_nowhere_is_an_error(db: sessionmaker[Session]) -> None:
    """A valid code of the Codeliste that the document doesn't print: so not the check digit
    alone catches the shift."""
    _, result = validate(db, PRINTED_PDF, lbs=[lbs(OTHER_VALID)])
    assert naming(errors(result), LBS_NOT_PRINTED, OTHER_VALID), result.data
    assert not naming(errors(result), LBS_INVALID, OTHER_VALID)


def test_a_code_printed_only_in_the_lbs_table_is_backed(db: sessionmaker[Session]) -> None:
    _, result = validate(db, document(table=[TABLE_ROW]))
    assert not naming(errors(result), LBS_NOT_PRINTED, CODE), result.data
    assert errors(result) == [], result.data


def test_a_printed_code_with_a_wrong_check_digit_is_an_error(db: sessionmaker[Session]) -> None:
    """Decision 76 (2): extraction keeps a misprint; `validate_draft` flags it."""
    misprint = BAD_DIGIT_PRINTED.replace(" ", "")
    _, result = validate(
        db, document(pv_extra=[lbs_bullet(BAD_DIGIT_PRINTED)]), lbs=[lbs(misprint)]
    )
    assert naming(errors(result), LBS_INVALID, misprint), result.data
    assert not naming(errors(result), LBS_NOT_PRINTED, misprint), "it is printed"


def test_a_printed_code_outside_the_codeliste_is_an_error(db: sessionmaker[Session]) -> None:
    printed = f"{NOT_IN_CODELISTE[:4]} {NOT_IN_CODELISTE[4:9]} {NOT_IN_CODELISTE[9:12]} 0"
    pdf = document(pv_extra=[lbs_bullet(printed)])
    _, result = validate(db, pdf, lbs=[lbs(NOT_IN_CODELISTE)])
    assert naming(errors(result), LBS_INVALID, NOT_IN_CODELISTE), result.data


# --- (d) topology vs the LBS structure -------------------------------------------------------


def test_topology_incompatible_with_lbs_is_warning(db: sessionmaker[Session]) -> None:
    """One consumption meter and nothing else cannot be 133 (Erzeugung mit getrennt gemessener
    Erzeugung needs a generation meter behind the grid connection)."""
    z1 = meter("Z1", "Bezug", ["Bezug"], None)
    _, result = validate(db, PRINTED_PDF, meters=[z1], components=[])
    assert naming(warnings(result), TOPOLOGY, CODE), result.data
    assert TOPOLOGY not in codes_of(errors(result))
    assert errors(result) == [], "a warning, not an error"


# --- (e) dangling references and the root ------------------------------------------------------


def test_a_dangling_upstream_is_an_error(db: sessionmaker[Session]) -> None:
    z2 = meter("Z2", "Erzeugung", ["Einspeisung"], "Z9")
    _, result = validate(db, PRINTED_PDF, meters=[Z1, z2])
    assert naming(errors(result), DANGLING_UPSTREAM, "Z9"), result.data


def test_a_dangling_attached_to_is_an_error(db: sessionmaker[Session]) -> None:
    g = {"kind": "G", "attached_to": "Z7"}
    _, result = validate(db, PRINTED_PDF, components=[g, WR_ON_Z2])
    assert naming(errors(result), DANGLING_ATTACHED, "Z7"), result.data


def test_a_topology_without_a_root_is_an_error(db: sessionmaker[Session]) -> None:
    z1 = meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"], "Z2")
    _, result = validate(db, PRINTED_PDF, meters=[z1, Z2])
    assert ROOTS in codes_of(errors(result)), result.data


def test_two_roots_are_reported(db: sessionmaker[Session]) -> None:
    """Assumption 6: the severity of two roots is open (Summenmessung structures have two
    meters at the grid connection), so only the report is pinned."""
    z2 = meter("Z2", "Erzeugung", ["Einspeisung"], None)
    _, result = validate(db, PRINTED_PDF, meters=[Z1, z2])
    assert ROOTS in codes_of(errors(result)) + codes_of(warnings(result)), result.data


# --- ruling 5: Summenzähler ------------------------------------------------------------------


SUM_PDF = document(pv_extra=[lbs_bullet(), "Z1 als Summenzähler"])


def test_a_summenzaehler_in_the_text_and_none_in_the_draft_is_a_warning(
    db: sessionmaker[Session],
) -> None:
    _, result = validate(db, SUM_PDF)
    assert SUM_MISSING in codes_of(warnings(result)), result.data
    assert SUM_MISSING not in codes_of(errors(result))


def test_a_draft_with_its_summenzaehler_gets_no_such_warning(db: sessionmaker[Session]) -> None:
    z1 = meter("Z1", "Summenzähler", ["Bezug", "Einspeisung"], None)
    _, result = validate(db, SUM_PDF, meters=[z1, Z2])
    assert SUM_MISSING not in codes_of(warnings(result)), result.data
