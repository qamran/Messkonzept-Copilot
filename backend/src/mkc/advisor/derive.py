"""Rule rows derived from verified data (MKC-37, new ruling 1 (a), decision 109).

One `derived` row per approved concept that has a Codeliste code, bound to the concept by
its record key. No model and no database: the same concepts give the same rows.

What the drawing shows becomes a condition (design section 9's attributes):

- `pv`: a `G` component; `battery`: a `B` component;
- `sve`: an `sVE` meter, or an `SV` or `sVE` component;
- with PV only: `generation_metered` is an `Erzeugung` meter; `feed_in` is `surplus` with a
  `Zweirichtung` meter, `full` with an `Einspeisung` meter and no `Zweirichtung` one, else
  unset;
- `battery_inverter`, `sve_modul14a` and `extra_households` stay unset: the drawing does not
  show them. They are prose conditions (`mkc.advisor.drafting`).

`lbs` holds the concept's Codeliste codes (others are dropped); the `concept` needs are the
meter purposes and component kinds the drawing has, so a row never excludes its own concept.
"""

import re
from collections.abc import Sequence
from typing import Any

from mkc.advisor.match import Concept
from mkc.advisor.rules import Rule
from mkc.reference.lbs import LbsStructure


def rule_id(concept_key: str, suffix: str = "") -> str:
    """A stable row id from a record key: `stromnetz-berlin:3.2` gives `stromnetz-berlin-3-2`."""
    slug = re.sub(r"[^a-z0-9]+", "-", concept_key.lower()).strip("-")
    return f"{slug}-{suffix}" if suffix else slug


def _when(concept: Concept) -> dict[str, Any]:
    purposes = {m.purpose for m in concept.body.meters}
    kinds = {c.kind for c in concept.body.components}
    pv = "G" in kinds
    when: dict[str, Any] = {
        "pv": pv,
        "battery": "B" in kinds,
        "sve": "sVE" in purposes or bool({"SV", "sVE"} & kinds),
    }
    if pv:
        when["generation_metered"] = "Erzeugung" in purposes
        if "Zweirichtung" in purposes:
            when["feed_in"] = "surplus"
        elif "Einspeisung" in purposes:
            when["feed_in"] = "full"
    return when


def derive_rules(concepts: Sequence[Concept], structures: Sequence[LbsStructure]) -> list[Rule]:
    """One `derived` row per concept with a Codeliste code, ordered by id. Two concepts whose
    record keys give the same id are an error (`ValueError`), never a silent overwrite."""
    names = {s.code: s.bezeichnung for s in structures}
    rules: dict[str, Rule] = {}
    for concept in concepts:
        codes = list(dict.fromkeys(e.code for e in concept.body.lbs if e.code in names))
        if not codes:
            continue
        rid = rule_id(concept.concept_key)
        if rid in rules:
            raise ValueError(f"two concepts derive the row id {rid!r}")
        rules[rid] = Rule.model_validate(
            {
                "id": rid,
                "concept_key": concept.concept_key,
                "title": f"{concept.body.number} {concept.body.title}",
                "when": _when(concept),
                "lbs": codes,
                "concept": {
                    "meter_purposes": sorted({m.purpose for m in concept.body.meters}),
                    "components": sorted({c.kind for c in concept.body.components}),
                },
                "status": "derived",
                "provenance": {
                    "sources": [
                        concept.concept_key,
                        *(f"LBS {code} {names[code]}" for code in codes),
                    ]
                },
            }
        )
    return [rules[rid] for rid in sorted(rules)]
