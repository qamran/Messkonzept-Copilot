"""MKC-37: synthetic dev scenarios for the matcher (coordinator ruling 3: fixtures, not the
local Berlin records).

No dev scenario set exists in the repo yet (E3 brings the real ones), so the test agent wrote
these. Everything is synthetic: the operator `musterstadt-netz` and its catalogue are made up;
the LBS codes are real Codeliste codes from `backend/data/lbs_structures.yaml`. Every expected
result follows mechanically from the rules and the catalogue below, not from domain recall:

- a rule applies when every condition of its `when` holds for the facts. Presence
  conditions (`pv`, `battery`, `sve`) read a missing object as absent (`battery` also reads
  `present: false` as absent), unless the key is in `facts.unknown` (`battery.present`): then
  neither `true` nor `false` holds. A value condition (`feed_in`, `generation_metered`,
  `battery_inverter`, `sve_modul14a`, `extra_households`) never holds for a value that is
  `None` or missing; `extra_households: true` holds for a count above 0, `false` for 0;
- a concept satisfies a rule when one of its `lbs` codes is in the rule's `lbs` and it meets
  the rule's `concept` needs (all `meter_purposes` and `components` present, none of the
  `no_meter_purposes` and `no_components`);
- only usable rules count (`derived`, `machine_verified`, `human_verified`; never
  `needs_review`); the score of a concept is the largest number of `when`
  conditions among the rules it satisfies; candidates are ordered by score (high first),
  then by the concept number in natural order, then by id.
"""

from datetime import UTC, datetime
from typing import Any

from mkc.advisor.facts import SiteFacts
from mkc.advisor.match import Concept
from mkc.advisor.rules import Rule
from mkc.extraction.draft import MesskonzeptDraft

OPERATOR = "musterstadt-netz"
OTHER_OPERATOR = "andere-netz"
DOCUMENT = "d" * 64
VERIFIER = "user_fixture"
DRAFTER = "openrouter:a/cheap"
CHECKER = "anthropic:c-haiku"
VERIFIED_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

# Codeliste codes (backend/data/lbs_structures.yaml)
VERBRAUCH = "9992000000026"  # Verbrauch mit einer Messlokation (Standard)
ERZEUGUNG_EINE_MELO = "9992000000034"  # Erzeugung mit einer Messlokation
ERZEUGUNG_UNGEMESSEN = "9992000000042"  # Erzeugung ohne getrennt gemessene Erzeugung
ERZEUGUNG_GEMESSEN = "9992000000133"  # Erzeugung mit getrennt gemessener Erzeugung
HINTERSCHALTUNG = "9992000000068"  # Verbrauch mit flexibler Hinterschaltung ohne Erzeugung
HINTERSCHALTUNG_PV = "9992000000076"  # ... und nicht getrennt gemessener Erzeugung


def meter(
    label: str, purpose: str, directions: list[str], upstream: str | None = None
) -> dict[str, Any]:
    return {"label": label, "purpose": purpose, "directions": directions, "upstream": upstream}


def concept(
    id: int,
    number: str,
    title: str,
    meters: list[dict[str, Any]],
    components: list[tuple[str, str]],
    lbs: list[tuple[str, str]],
    operator: str = OPERATOR,
) -> Concept:
    """A catalogue record; `components` are (kind, attached_to), `lbs` (code, provenance)."""
    body = MesskonzeptDraft.model_validate(
        {
            "operator": operator,
            "number": number,
            "title": title,
            "applications": [title],
            "meters": meters,
            "components": [{"kind": k, "attached_to": a} for k, a in components],
            "lbs": [
                {"code": code, "provenance": prov, "rationale": "synthetic fixture"}
                for code, prov in lbs
            ],
            "footnotes": [],
            "source": {"document": DOCUMENT, "page": int(number) + 2},
        }
    )
    return Concept(id=id, concept_key=f"{operator}:{number}", body=body)


Z1_BEZUG = meter("Z1", "Bezug", ["Bezug"])
Z1_ZWEI = meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"])
Z1_EIN = meter("Z1", "Einspeisung", ["Einspeisung"])
Z2_ERZ = meter("Z2", "Erzeugung", ["Einspeisung"], upstream="Z1")
ZSV = meter("Zsv", "sVE", ["Bezug"], upstream="Z1")

C1 = concept(101, "1", "Bezug ohne Erzeugung", [Z1_BEZUG], [], [(VERBRAUCH, "stated")])
C2 = concept(
    102,
    "2",
    "PV Überschuss",
    [Z1_ZWEI],
    [("G", "Z1"), ("WR", "Z1")],
    [(ERZEUGUNG_UNGEMESSEN, "stated")],
)
C3 = concept(
    103,
    "3",
    "PV Überschuss mit Erzeugungszähler",
    [Z1_ZWEI, Z2_ERZ],
    [("G", "Z2"), ("WR", "Z2")],
    [(ERZEUGUNG_GEMESSEN, "inferred")],
)
C4 = concept(
    104,
    "4",
    "PV mit Speicher am gemeinsamen Wechselrichter",
    [Z1_ZWEI],
    [("G", "Z1"), ("B", "Z1"), ("WR", "Z1")],
    [(ERZEUGUNG_UNGEMESSEN, "stated")],
)
C5 = concept(
    105,
    "5",
    "Wärmepumpe Modul 2",
    [Z1_BEZUG, ZSV],
    [("SV", "Zsv"), ("SE", "Zsv")],
    [(HINTERSCHALTUNG, "stated")],
)
C6 = concept(
    106,
    "6",
    "PV und Wärmepumpe Modul 2",
    [Z1_ZWEI, ZSV],
    [("G", "Z1"), ("SV", "Zsv"), ("SE", "Zsv")],
    [(HINTERSCHALTUNG_PV, "stated")],
)
C7 = concept(
    107, "7", "Volleinspeisung", [Z1_EIN], [("G", "Z1")], [(ERZEUGUNG_EINE_MELO, "stated")]
)
C8 = concept(
    108,
    "8",
    "PV Überschuss (Variante)",
    [Z1_ZWEI],
    [("G", "Z1"), ("WR", "Z1")],
    [(ERZEUGUNG_UNGEMESSEN, "inferred")],
)
OTHER_C1 = concept(
    201, "1", "Bezug ohne Erzeugung", [Z1_BEZUG], [], [(VERBRAUCH, "stated")], OTHER_OPERATOR
)

CATALOGUE = [C1, C2, C3, C4, C5, C6, C7, C8, OTHER_C1]
"""Both operators' records: `match` must keep only the asked operator's."""


def rule(
    id: str,
    when: dict[str, Any],
    lbs: list[str],
    needs: dict[str, Any] | None = None,
    *,
    status: str = "derived",
) -> Rule:
    """A rule row in one of the four states (new ruling 1, 01.12.2026)."""
    provenance: dict[str, Any] = {"sources": [f"synthetic fixture {id}"]}
    if status != "derived":
        provenance |= {
            "drafted_by": DRAFTER,
            "citation": {"document": DOCUMENT, "page": 3, "quote": "nur mit Speicher"},
        }
    if status in ("machine_verified", "human_verified"):
        provenance["checked_by"] = CHECKER
    human = status == "human_verified"
    return Rule.model_validate(
        {
            "id": id,
            "title": f"Rule {id}",
            "when": when,
            "lbs": lbs,
            "concept": needs or {},
            "status": status,
            "provenance": provenance,
            "verified_by": VERIFIER if human else None,
            "verified_at": VERIFIED_AT if human else None,
        }
    )


NO_PV_NO_SVE = {"pv": False, "sve": False}
SURPLUS = {"pv": True, "feed_in": "surplus"}

R_BEZUG = rule("bezug", NO_PV_NO_SVE, [VERBRAUCH], {"meter_purposes": ["Bezug"]})
R_PV = rule(
    "pv-ueberschuss",
    SURPLUS | {"generation_metered": False, "battery": False, "sve": False},
    [ERZEUGUNG_UNGEMESSEN],
    {
        "meter_purposes": ["Zweirichtung"],
        "components": ["G"],
        "no_components": ["B"],
        "no_meter_purposes": ["Erzeugung"],
    },
)
R_PV_METERED = rule(
    "pv-erzeugungszaehler",
    SURPLUS | {"generation_metered": True, "sve": False},
    [ERZEUGUNG_GEMESSEN],
    {"meter_purposes": ["Erzeugung"]},
)
R_PV_BATTERY = rule(
    "pv-speicher-gemeinsam",
    SURPLUS
    | {"generation_metered": False, "battery": True, "battery_inverter": "shared", "sve": False},
    [ERZEUGUNG_UNGEMESSEN],
    {"components": ["G", "B"]},
    status="machine_verified",  # the shared inverter is a prose condition
)
R_HEAT_PUMP = rule(
    "wp-modul2",
    {"pv": False, "sve_modul14a": 2},
    [HINTERSCHALTUNG],
    {"meter_purposes": ["sVE"]},
    status="human_verified",
)
R_PV_HEAT_PUMP = rule(
    "pv-wp-modul2",
    SURPLUS | {"sve_modul14a": 2},
    [HINTERSCHALTUNG_PV],
    {"meter_purposes": ["Zweirichtung", "sVE"]},
)
R_FULL = rule(
    "volleinspeisung",
    {"pv": True, "feed_in": "full"},
    [ERZEUGUNG_EINE_MELO],
    {"meter_purposes": ["Einspeisung"]},
)

RULES = [R_BEZUG, R_PV, R_PV_METERED, R_PV_BATTERY, R_HEAT_PUMP, R_PV_HEAT_PUMP, R_FULL]


def facts(**fields: Any) -> SiteFacts:
    return SiteFacts.model_validate({"operator_id": OPERATOR, **fields})


def pv(feed_in: str | None = "surplus", generation_metered: bool | None = False) -> dict[str, Any]:
    return {"kwp": 9.5, "feed_in": feed_in, "generation_metered": generation_metered}


HEAT_PUMP_2 = [{"type": "heat_pump", "modul14a": 2}]

DEV_SCENARIOS: list[tuple[str, SiteFacts, str, list[str]]] = [
    # (name, facts, expected status, expected candidate numbers in order)
    ("household-without-pv", facts(), "match", ["1"]),
    ("pv-surplus-two-equal-concepts", facts(pv=pv()), "ambiguous", ["2", "8"]),
    ("pv-generation-metered", facts(pv=pv(generation_metered=True)), "match", ["3"]),
    (
        "pv-battery-shared-inverter",
        facts(pv=pv(), battery={"present": True, "inverter": "shared"}),
        "match",
        ["4"],
    ),
    ("heat-pump-modul2", facts(sve=HEAT_PUMP_2), "match", ["5"]),
    (
        "pv-surplus-and-heat-pump-modul2",
        facts(pv=pv(generation_metered=None), sve=HEAT_PUMP_2),
        "match",
        ["6"],
    ),
    ("pv-full-feed-in", facts(pv=pv(feed_in="full", generation_metered=None)), "match", ["7"]),
    (
        "pv-battery-separate-inverter",
        facts(pv=pv(), battery={"present": True, "inverter": "separate"}),
        "none",
        [],
    ),
    ("heat-pump-modul1", facts(sve=[{"type": "heat_pump", "modul14a": 1}]), "none", []),
    ("pv-generation-meter-unknown", facts(pv=pv(generation_metered=None)), "none", []),
]
