"""Shared helpers for the MKC-28 tests (`validate_draft` and the LBS inference).

Every guessed name lives here, so a coordinator ruling on a name changes one place:

- The tool: `validate_draft` through `default_registry(sessions=..., documents=DocumentOps(
  sessions, store, vision=client))` (as `read_diagram`, MKC-26), args `{draft}`.
- Its result `data`: `errors` and `warnings` (lists of objects with a `code`; other fields
  open), `candidates` (objects with `code`, `condition`, `rationale`; `[]` when no inference
  ran) and, when inference ran, the prompt version `infer_lbs.v1` somewhere in it.
- The finding codes below.
- The inference reply: one JSON object `{"candidates": [{code, condition, rationale}]}` as
  plain text, the same way `read_diagram` reads its reply (`rationale_reply`).

The document is the MKC-26 synthetic catalogue (`tests/extraction/diagrams.py`): cover,
legend (p. 2), concept 3 (p. 3, Z 1, Z 2, G, an inverter with `*2`), concept 12 (p. 4, Z 1
only), concept 3.3 (p. 5); here optionally with an `LBS` bullet or other lines under concept
3's applications, and a ruled LBS table on a sixth page (Berlin layout, `synthetic.py`).
"""

import json
from collections.abc import Sequence
from typing import Any

from mkc.harness.tools import ToolResult
from tests.extraction.conftest import A4, Text, layout_pdf, ruled_table
from tests.extraction.diagrams import (
    BERLIN,
    LEGEND,
    PAGES,
    PLAIN_PAGE,
    PV_PAGE,
    TWO_WR_PAGE,
    concept_page,
    legend_page,
)
from tests.extraction.synthetic import LBS_HEADER, LBS_WIDTHS

# --- codes ---------------------------------------------------------------------------------

PRINTED = "9992 00000 013 3"  # as Berlin prints it (concept 3's LBS bullet)
CODE = "9992000000133"  # Erzeugung mit getrennt gemessener Erzeugung (Codeliste p. 25)
SHIFTED = "9992000000013"  # wave 4: Haiku shifted the printed digits (fails the check digit)
OTHER_VALID = "9992000000042"  # in the Codeliste, valid check digit, printed nowhere here
NOT_IN_CODELISTE = "9992000000050"  # valid check digit, but no structure of the Codeliste
BAD_DIGIT_PRINTED = "9992 00000 013 4"  # an operator's misprint: the check digit fails
CONSUMPTION = "9992000000026"  # Verbrauch mit einer Messlokation (Standard)
FLAT_RATE = "9992000000018"  # Verbrauch ohne Messlokation (Pauschal)
INVENTED = "1234567890120"  # valid check digit, no structure: a model's invention
CONDITION = "mit gemessener Erzeugung"


def all_codes() -> list[str]:
    from mkc.reference.lbs import load_lbs

    return [s.code for s in load_lbs()]


# --- finding codes (assumption 2) ----------------------------------------------------------

SCHEMA = "schema"
LABEL_MISSING = "label_not_in_text"  # rule (b): a meter label or component the text doesn't back
LBS_INVALID = "lbs_invalid"  # rule (c): check digit fails or no structure of the Codeliste
LBS_NOT_PRINTED = "lbs_not_printed"  # rule (c): a `stated` code not printed in text or table
TOPOLOGY = "topology_lbs_mismatch"  # rule (d), a warning
DANGLING_UPSTREAM = "dangling_upstream"  # rule (e)
DANGLING_ATTACHED = "dangling_attached_to"  # rule (e)
ROOTS = "root_count"  # rule (e): not exactly one meter at the grid connection
NOT_CANDIDATE = "inferred_not_candidate"  # ruling 2: an `inferred` code outside the candidates
SUM_MISSING = "summenzaehler_missing"  # ruling 5: the text names a Summenzähler, the draft none

# --- the document --------------------------------------------------------------------------

TABLE_PAGE = 6


def lbs_bullet(printed: str = PRINTED, condition: str = CONDITION) -> str:
    """An `LBS` bullet as `extract_text` reads it (decision 76)."""
    return f"• LBS {printed} ({condition})"


def document(
    *, pv_extra: Sequence[str] = (), table: Sequence[tuple[str, str, str]] | None = None
) -> bytes:
    """Cover, legend, concepts 3, 12 and 3.3 (pages 3 to 5), and with `table` a ruled LBS table
    on page 6: rows of (concepts as printed, code as printed, Bezeichnung)."""
    pages: list[list[Any]] = [
        [Text(72, 72, "Netz Musterstadt GmbH Messkonzepte", 14)],
        legend_page(LEGEND),
    ]
    for page in (PV_PAGE, PLAIN_PAGE, TWO_WR_PAGE):
        number, title, diagram, notes = PAGES[page]
        pages.append(
            concept_page(number, title, diagram, notes, pv_extra if page == PV_PAGE else ())
        )
    if table is not None:
        rows = [LBS_HEADER, *([[c], [code], [label]] for c, code, label in table)]
        items, _ = ruled_table(56, 100, LBS_WIDTHS, rows)
        pages.append(items)
    return layout_pdf(pages, A4)


TABLE_ROW = ("3 / 3.2", PRINTED, "Erzeugung mit getrennt gemessener Erzeugung")

# --- drafts --------------------------------------------------------------------------------


def meter(label: str, purpose: str, directions: list[str], upstream: str | None) -> dict[str, Any]:
    return {"label": label, "purpose": purpose, "directions": directions, "upstream": upstream}


Z1 = meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"], None)
Z2 = meter("Z2", "Erzeugung", ["Einspeisung"], "Z1")
G_ON_Z2 = {"kind": "G", "attached_to": "Z2"}
WR_ON_Z2 = {"kind": "WR", "attached_to": "Z2"}


def lbs(
    code: str = CODE, provenance: str = "stated", condition: str | None = CONDITION
) -> dict[str, Any]:
    return {
        "code": code,
        "condition": condition,
        "provenance": provenance,
        "rationale": "printed in the concept's LBS bullet"
        if provenance == "stated"
        else "derived from the topology",
    }


def draft(
    digest: str,
    *,
    meters: list[dict[str, Any]] | None = None,
    components: list[dict[str, Any]] | None = None,
    codes: list[dict[str, Any]] | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    """Concept 3 (p. 3) as a correct draft: Z1 at the grid connection, Z2 the generation
    meter under it, G and the inverter on Z2, the printed code 133 `stated`."""
    number, printed_title, _, notes = PAGES[PV_PAGE]
    return {
        "operator": BERLIN,
        "number": number,
        "title": printed_title if title is None else title,
        "applications": ["PV-Anlagen"],
        "meters": [Z1, Z2] if meters is None else meters,
        "components": [G_ON_Z2, WR_ON_Z2] if components is None else components,
        "lbs": [lbs()] if codes is None else codes,
        "footnotes": list(notes),
        "source": {"document": digest, "page": PV_PAGE},
    }


# --- the result ----------------------------------------------------------------------------


def errors(result: ToolResult) -> list[dict[str, Any]]:
    assert result.ok, result
    return list(result.data["errors"])


def warnings(result: ToolResult) -> list[dict[str, Any]]:
    assert result.ok, result
    return list(result.data["warnings"])


def codes_of(findings: list[dict[str, Any]]) -> list[str]:
    return [f["code"] for f in findings]


def naming(findings: list[dict[str, Any]], code: str, text: str) -> list[dict[str, Any]]:
    """The findings of `code` whose JSON names `text` (field names other than `code` open)."""
    return [f for f in findings if f["code"] == code and text in json.dumps(f, ensure_ascii=False)]


def candidates(result: ToolResult) -> list[dict[str, Any]]:
    assert result.ok, result
    return list(result.data["candidates"])


# --- the inference reply (assumption 7) ----------------------------------------------------


def rationale(code: str) -> str:
    return f"Rationale for {code}: the topology fits its object composition."


def rationale_reply(codes: Sequence[str] | None = None) -> str:
    """The `infer_lbs` reply: a rationale for every code given (default: all 15 structures and
    an invented one), so the test does not need to know which candidates code computed."""
    chosen = [*all_codes(), INVENTED] if codes is None else list(codes)
    return json.dumps(
        {"candidates": [{"code": c, "condition": None, "rationale": rationale(c)} for c in chosen]}
    )
