"""MKC-317: real-shaped fixtures for the 'yes' case of 02.12.2026.

In production, PV surplus, a battery on its own inverter and an own generation meter "yes"
gave Messkonzept 3.3, 4.2 and 5.2 at once: their rows had the same conditions, and no site
fact could tell them apart. Their titles, as the operator prints them, differ in two things:

- "mit Erzeugungsmessung" (3.3, one generation meter) against "mit Erzeugungsmessungen"
  (4.2 and 5.2, several generation plants, each measured);
- "Abgrenzungsmessung" (4.2, a delimitation measurement between the plants, e.g. for
  different EEG tariffs) against "ohne Abgrenzungsmessung" (5.2).

Everything here is synthetic (no PDF, no record copied from the catalogue). The concepts are
shaped like the operator's 3.x, 4.x and 5.x battery concepts: number, title and page as
printed in the headings (the titles as `backend/data/rules.yaml` names them) and the stated
Codeliste codes those rows carry (4.x 9992000000167 and 9992000000159, 5.x 9992000000084
and 9992000000133). The drawings are **assumed** (no record of 4.x or 5.x is in the repo):
the plural titles get two `Erzeugung` meters, 4.x also an `Abgrenzung` meter, so the title
and the drawing agree. The 2.x and 3.x concepts come from `conditional_fixtures` (MKC-315).

The rows are those `mkc advisor rules sync` stores: `derive_rules` over the catalogue and the
drafted prose rows of these concepts read from the real `rules.yaml` (each binds its
concept; their conditions are `battery_inverter: shared` or `separate`). The prose rows of
3.x, 4.x and 5.x are set to `machine_verified` explicitly, 2.2's to `human_verified` (as in
`conditional_fixtures.PROSE`), so a later re-draft of the file cannot change the tests.
Nothing here builds a rule row with a new condition by hand: today's `RuleWhen` forbids
unknown keys, so such a row is built inside a test, never at import time.
"""

from typing import Any

from mkc.advisor.derive import derive_rules
from mkc.advisor.facts import SiteFacts
from mkc.advisor.match import Concept
from mkc.advisor.rules import Rule, load_rules_file
from mkc.extraction.draft import MesskonzeptDraft
from mkc.reference.lbs import load_lbs
from tests.advisor.conditional_fixtures import (
    B21,
    B22,
    B32,
    B33,
    BERLIN,
    BERLIN_HASH,
    GEMESSEN,
    PROSE,
)

KASKADE_GEMESSEN = "9992000000167"  # Erzeugungskaskade mit gemessener und ungemessener Erz.
KASKADE_UNGEMESSEN = "9992000000159"  # Erzeugungskaskade mit ungemessener Erzeugung
FLEXIBEL_GEMESSEN = "9992000000084"  # Verbrauch ... getrennt gemessener flexibler Erzeugung

SEVERAL = "pv.several_plants"
DELIMITATION = "pv.delimitation"
GENERATION = "pv.generation_metered"


def _meter(label: str, purpose: str, directions: list[str], upstream: str | None) -> Any:
    return {"label": label, "purpose": purpose, "directions": directions, "upstream": upstream}


def several_concept(
    id: int, number: str, title: str, page: int, *, delimitation: bool, codes: list[str]
) -> Concept:
    """A synthetic record shaped like the operator's 4.x (`delimitation`) or 5.x concept:
    two generation plants, each with an `Erzeugung` meter, and a battery."""
    meters = [
        _meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"], None),
        _meter("Z2", "Erzeugung", ["Einspeisung"], "Z1"),
        _meter("Z3", "Erzeugung", ["Einspeisung"], "Z1"),
    ]
    if delimitation:
        meters.append(_meter("Z4", "Abgrenzung", ["Bezug", "Einspeisung"], "Z1"))
    body = MesskonzeptDraft.model_validate(
        {
            "operator": BERLIN,
            "number": number,
            "title": title,
            "applications": ["PV-Anlagen"],
            "meters": meters,
            "components": [
                {"kind": "G", "attached_to": "Z2"},
                {"kind": "G", "attached_to": "Z3"},
                {"kind": "B", "attached_to": "Z2"},
                {"kind": "WR", "attached_to": "Z2"},
            ],
            "lbs": [
                {"code": code, "provenance": "stated", "rationale": "synthetic fixture"}
                for code in codes
            ],
            "footnotes": [],
            "source": {"document": BERLIN, "page": page},
        }
    )
    return Concept(id=id, concept_key=number, body=body, document_hash=BERLIN_HASH)


_TITLE_4 = "Überschusseinspeisung mit Erzeugungsmessungen, Abgrenzungsmessung und mit Speicher"
_TITLE_5 = "Überschusseinspeisung mit Erzeugungsmessungen, ohne Abgrenzungsmessung und mit Speicher"
_KASKADE = [KASKADE_GEMESSEN, KASKADE_UNGEMESSEN]
_FLEXIBEL = [FLEXIBEL_GEMESSEN, GEMESSEN]

B41 = several_concept(
    341, "4.1", f"{_TITLE_4} (gemeinsamer Wechselrichter)", 18, delimitation=True, codes=_KASKADE
)
B42 = several_concept(
    342, "4.2", f"{_TITLE_4} (separate Wechselrichter)", 19, delimitation=True, codes=_KASKADE
)
B51 = several_concept(
    351, "5.1", f"{_TITLE_5} (gemeinsamer Wechselrichter)", 22, delimitation=False, codes=_FLEXIBEL
)
B52 = several_concept(
    352, "5.2", f"{_TITLE_5} (separate Wechselrichter)", 23, delimitation=False, codes=_FLEXIBEL
)

SEPARATING_CATALOGUE = [B21, B22, B32, B33, B41, B42, B51, B52]
"""2.x and 3.x from MKC-315, plus 4.x and 5.x (the shared-inverter twins stay out)."""

CONCEPT_33 = B33.record_key
CONCEPT_42 = B42.record_key
CONCEPT_52 = B52.record_key

SEPARATING_DERIVED = derive_rules(SEPARATING_CATALOGUE, load_lbs())

_NEW_KEYS = {c.record_key for c in (B41, B42, B51, B52)}


def _machine_verified(row: Rule) -> Rule:
    """The row as `machine_verified`; a review reason or request a re-draft may leave is
    dropped (only a row in review has one)."""
    cleared = {"review_reason": None, "review_requested_by": None, "review_requested_at": None}
    return Rule.model_validate(row.model_dump() | cleared | {"status": "machine_verified"})


_PROSE_45 = sorted(
    (_machine_verified(r) for r in load_rules_file() if r.concept_key in _NEW_KEYS),
    key=lambda r: r.id,
)
SEPARATING_PROSE = [
    _machine_verified(r) if r.concept_key in (B32.record_key, B33.record_key) else r for r in PROSE
] + _PROSE_45
"""The drafted prose rows of the eight concepts (2.2 `human_verified`, the others
`machine_verified`)."""

SEPARATING_RULES = [*SEPARATING_DERIVED, *SEPARATING_PROSE]


def yes_case(listed: bool = False, **pv: Any) -> SiteFacts:
    """The 'yes' case: PV surplus with an own generation meter, a battery on its own inverter,
    no §14a device, no further household. `pv` sets the new facts (`several_plants`,
    `delimitation`); `listed` puts the new facts that are not set in `unknown`, as the
    extraction lists an unstated fact."""
    data: dict[str, Any] = {"kwp": None, "feed_in": "surplus", "generation_metered": True}
    data |= pv
    unknown = ["pv.kwp"]
    if listed:
        unknown += [
            key
            for key, name in ((SEVERAL, "several_plants"), (DELIMITATION, "delimitation"))
            if name not in pv
        ]
    return SiteFacts.model_validate(
        {
            "operator_id": BERLIN,
            "pv": data,
            "battery": {"present": True, "inverter": "separate"},
            "sve": [],
            "extra_households": 0,
            "unknown": unknown,
        }
    )
