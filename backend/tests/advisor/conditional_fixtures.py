"""MKC-315: real-shaped fixtures for the production case of 02.12.2026.

The user's first live try in production: "Einfamilienhaus mit PV-Anlage,
Überschusseinspeisung, Speicher mit eigenem Wechselrichter, keine Wärmepumpe." The facts
were PV surplus, a battery on its own inverter, no §14a device; the generation meter and the
further households were not stated (listed unknown). The advisor answered "No matching
concept".

Everything here is synthetic (no PDF, no record copied from the catalogue): four concepts
shaped like the operator's battery concepts 2.1, 2.2, 3.2 and 3.3 (drawing, stated Codeliste
code, number and title as printed in the operator's headings), their rows derived by
`derive_rules` (as `mkc advisor rules sync` does) and the drafted prose rows of those four
concepts taken from the real `backend/data/rules.yaml` (each binds its concept by
`concept_key`; their conditions are `battery_inverter: shared` or `separate`).

One deliberate change, stated here: in `rules.yaml` the 2.2 prose row is `needs_review`
(its quote was not verbatim, see `handoff/lane-b.md`). A concept with an own `needs_review`
row is never a candidate (MKC-37, ruling A), so with the file's row the production case can
only ever end at "waits for review". `PROSE` therefore holds 2.2's row as `human_verified`
(the review the user does on `/advisor/rules`); `PROSE_AS_FILED` holds it as `needs_review`,
as filed, for the test that a held-back concept never becomes a conditional candidate. Both
set 2.2's status explicitly, so a later re-draft of the file cannot change the tests.

What follows from the rules (mechanically, see `match.py`'s docstring):

- derived rows: 2.x `pv`, `battery`, `sve: false`, `generation_metered: false`,
  `feed_in: surplus` (the stated 9992000000042 has a required Verbrauch MaLo); 3.x the same
  with `generation_metered: true` (9992000000133, an `Erzeugung` meter);
- prose rows: 2.1 and 3.2 `battery_inverter: shared`; 2.2 and 3.3 `separate`;
- so for the production facts 2.1 and 3.2 contradict a known fact (the inverter); 2.2 fails
  only on the unknown generation meter (it needs "no"), 3.3 likewise (it needs "yes"). No
  row has an `extra_households` condition.
"""

from typing import Any

from mkc.advisor.derive import derive_rules
from mkc.advisor.facts import SiteFacts
from mkc.advisor.match import Concept
from mkc.advisor.rules import Rule, load_rules_file
from mkc.extraction.draft import MesskonzeptDraft
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import VERIFIED_AT, VERIFIER

BERLIN = "stromnetz-berlin"
BERLIN_HASH = "b" * 64
"""The records' `document_hash` column (synthetic); the bodies' `source.document` differs."""

UNGEMESSEN = "9992000000042"  # Erzeugung ohne getrennt gemessene Erzeugung
GEMESSEN = "9992000000133"  # Erzeugung mit getrennt gemessener Erzeugung


def _meter(label: str, purpose: str, directions: list[str], upstream: str | None = None) -> Any:
    return {"label": label, "purpose": purpose, "directions": directions, "upstream": upstream}


Z1 = _meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"])
Z2 = _meter("Z2", "Erzeugung", ["Einspeisung"], upstream="Z1")


def berlin_concept(id: int, number: str, title: str, page: int, *, metered: bool) -> Concept:
    """A synthetic record shaped like the operator's concept `number` (PV and battery)."""
    meters = [Z1, Z2] if metered else [Z1]
    at = "Z2" if metered else "Z1"
    body = MesskonzeptDraft.model_validate(
        {
            "operator": BERLIN,
            "number": number,
            "title": title,
            "applications": ["PV-Anlagen"],
            "meters": meters,
            "components": [
                {"kind": "G", "attached_to": at},
                {"kind": "B", "attached_to": at},
                {"kind": "WR", "attached_to": at},
            ],
            "lbs": [
                {
                    "code": GEMESSEN if metered else UNGEMESSEN,
                    "provenance": "stated",
                    "rationale": "synthetic fixture",
                }
            ],
            "footnotes": [],
            "source": {"document": BERLIN, "page": page},
        }
    )
    return Concept(id=id, concept_key=number, body=body, document_hash=BERLIN_HASH)


B21 = berlin_concept(
    321,
    "2.1",
    "Überschusseinspeisung ohne Erzeugungsmessung und mit Speicher (gemeinsamer Wechselrichter)",
    12,
    metered=False,
)
B22 = berlin_concept(
    322,
    "2.2",
    "Überschusseinspeisung ohne Erzeugungsmessung und mit Speicher (separate Wechselrichter)",
    13,
    metered=False,
)
B32 = berlin_concept(
    332,
    "3.2",
    "Überschusseinspeisung mit Erzeugungsmessung und mit Speicher (gemeinsamer Wechselrichter)",
    15,
    metered=True,
)
B33 = berlin_concept(
    333,
    "3.3",
    "Überschusseinspeisung mit Erzeugungsmessung und mit Speicher (separate Wechselrichter)",
    16,
    metered=True,
)
BERLIN_CATALOGUE = [B21, B22, B32, B33]

DERIVED = derive_rules(BERLIN_CATALOGUE, load_lbs())

_KEYS = {c.record_key for c in BERLIN_CATALOGUE}
_FILED = sorted((r for r in load_rules_file() if r.concept_key in _KEYS), key=lambda r: r.id)
KEY_22 = f"{BERLIN}:2.2"


def _with_22(row: Rule, status: str) -> Rule:
    """2.2's row with `status` set explicitly, so a later re-draft of the file cannot change
    what the tests mean; the other rows stay as filed."""
    if row.concept_key != KEY_22:
        return row
    human = status == "human_verified"
    raw = row.model_dump() | {
        "status": status,
        "verified_by": VERIFIER if human else None,
        "verified_at": VERIFIED_AT if human else None,
        "review_reason": None if human else "quote not on page 13",
    }
    return Rule.model_validate(raw)


PROSE_AS_FILED = [_with_22(r, "needs_review") for r in _FILED]
"""The four concepts' drafted rows as `rules.yaml` holds them (2.2 `needs_review`)."""

PROSE = [_with_22(r, "human_verified") for r in _FILED]
"""The same rows with 2.2's reviewed by a person (`human_verified`)."""

BERLIN_RULES = [*DERIVED, *PROSE]


def production_facts(**changes: Any) -> SiteFacts:
    """The facts of 02.12.2026 as the advisor extracted them; `changes` answer questions."""
    data: dict[str, Any] = {
        "operator_id": BERLIN,
        "pv": {"kwp": None, "feed_in": "surplus", "generation_metered": None},
        "battery": {"present": True, "inverter": "separate"},
        "sve": [],
        "extra_households": None,
        "unknown": ["pv.kwp", "pv.generation_metered", "extra_households"],
    }
    return SiteFacts.model_validate(data | changes)


def answered(generation_metered: bool, extra_households: int = 0) -> SiteFacts:
    """The production facts after both questions are answered.

    MKC-317: a generation meter "yes" also answers the nested question "several generation
    plants?" with "no" (one plant, as at the production site), so 3.3 is the one match;
    without it 3.3 would wait on that question (its derived row now says one plant)."""
    pv: dict[str, Any] = {
        "kwp": None,
        "feed_in": "surplus",
        "generation_metered": generation_metered,
    }
    if generation_metered:
        pv["several_plants"] = False
    return production_facts(
        pv=pv,
        extra_households=extra_households,
        unknown=["pv.kwp"],
    )
