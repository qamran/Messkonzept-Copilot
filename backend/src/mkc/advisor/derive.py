"""Rule rows derived from verified data (MKC-37, new ruling 1 (a), decision 109).

One `derived` row per approved concept that has a Codeliste code, bound to the concept by
its record key. No model and no database: the same concepts give the same rows.

What the drawing shows becomes a condition (design section 9's attributes):

- `pv`: a `G` component; `battery`: a `B` component;
- `sve`: an `sVE` meter, or an `SV` or `sVE` component;
- with PV only: `generation_metered` is an `Erzeugung` meter;
- `feed_in` (coordinator ruling 1, 01.12.2026): the drawing does not decide it (a
  `Zweirichtung` meter is drawn for surplus and full feed-in alike), so it comes only from the
  concept's stated Codeliste structures: `surplus` when, with PV, every stated structure with
  an Erzeugung MaLo also has a required Verbrauch MaLo; else unset (a drafted row may state it);
- `battery_inverter`, `sve_modul14a` and `extra_households` stay unset: the drawing does not
  show them. They are prose conditions (`mkc.advisor.drafting`).
- MKC-317 (coordinator ruling 1, decision 122): with an own generation meter, the title as
  the operator prints it gives `several_plants` ("Erzeugungsmessungen" true, "Erzeugungsmessung"
  false) and `delimitation` ("ohne Abgrenzungsmessung" false, any other "Abgrenzungsmessung"
  true), read after `normalise_title` (the PDF's split words and whitespace) and without
  regard to case. A title naming neither leaves them unset. MKC-365.2 (decision 328, amends
  decision 122 (2)): a singular title over two or more `Erzeugung` meters (distinct labels)
  gives `several_plants` true, as Berlin's record 5 prints "Erzeugungsmessung" over two
  generation meters; the plural and a title naming neither read as before.

`lbs` holds the concept's Codeliste codes (others are dropped); the `concept` needs are the
meter purposes and component kinds the drawing has, so a row never excludes its own concept.
"""

import re
from collections.abc import Sequence
from typing import Any

from mkc.advisor.match import Concept
from mkc.advisor.rules import Rule
from mkc.reference.lbs import LbsStructure, count_range


def rule_id(concept_key: str, suffix: str = "") -> str:
    """A stable row id from a record key: `stromnetz-berlin:3.2` gives `stromnetz-berlin-3-2`."""
    slug = re.sub(r"[^a-z0-9]+", "-", concept_key.lower()).strip("-")
    return f"{slug}-{suffix}" if suffix else slug


_SPLIT_WORD = re.compile(r"(\w)-\s+(?!(?:und|oder|bzw|sowie)\b)([a-zäöüß])")
"""A word the PDF split at the line end ("Erzeugungsmessun- gen", the rest in lower case); a
German suspended hyphen before a conjunction ("Erzeugungs- und ...") is not one."""

_PLURAL = re.compile(r"erzeugungsmessungen\b", re.IGNORECASE)
_SINGULAR = re.compile(r"erzeugungsmessung\b", re.IGNORECASE)
_WITHOUT_DELIMITATION = re.compile(r"\bohne\s+abgrenzungsmessung", re.IGNORECASE)
_DELIMITATION = re.compile(r"abgrenzungsmessung", re.IGNORECASE)


def normalise_title(title: str) -> str:
    """The title with soft hyphens dropped, split words joined and whitespace collapsed."""
    text = " ".join(title.replace("\u00ad", "").split())
    return _SPLIT_WORD.sub(r"\1\2", text)


def _plants(title: str, generation_meters: int = 1) -> dict[str, bool]:
    """`several_plants` and `delimitation` as the title states them (empty if it does not);
    a singular title over two or more generation meters is several plants (decision 328)."""
    text = normalise_title(title)
    found: dict[str, bool] = {}
    if _PLURAL.search(text):
        found["several_plants"] = True
    elif _SINGULAR.search(text):
        found["several_plants"] = generation_meters >= 2
    if _WITHOUT_DELIMITATION.search(text):
        found["delimitation"] = False
    elif _DELIMITATION.search(text):
        found["delimitation"] = True
    return found


def _decides_surplus(structure: LbsStructure) -> bool | None:
    """True: a required Verbrauch MaLo next to an Erzeugung one; False: the Verbrauch MaLo is
    optional or missing; None: no Erzeugung MaLo, so the structure says nothing on feed-in."""
    malos = [
        (o.richtung, count_range(o.anzahl)[0]) for o in structure.objects if o.objekt == "MaLo"
    ]
    if not any(direction == "Erzeugung" and low >= 1 for direction, low in malos):
        return None
    return any(direction == "Verbrauch" and low >= 1 for direction, low in malos)


def _feed_in(concept: Concept, structures: dict[str, LbsStructure]) -> str | None:
    verdicts = [
        _decides_surplus(structures[e.code])
        for e in concept.body.lbs
        if e.provenance == "stated" and e.code in structures
    ]
    decided = [v for v in verdicts if v is not None]
    return "surplus" if decided and all(decided) else None


def _when(concept: Concept, structures: dict[str, LbsStructure]) -> dict[str, Any]:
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
        if when["generation_metered"]:
            meters = {m.label for m in concept.body.meters if m.purpose == "Erzeugung"}
            when |= _plants(concept.body.title, len(meters))
        feed_in = _feed_in(concept, structures)
        if feed_in is not None:
            when["feed_in"] = feed_in
    return when


def derive_rules(concepts: Sequence[Concept], structures: Sequence[LbsStructure]) -> list[Rule]:
    """One `derived` row per concept with a Codeliste code, ordered by id. Two concepts whose
    record keys give the same id are an error (`ValueError`), never a silent overwrite."""
    by_code = {s.code: s for s in structures}
    names = {s.code: s.bezeichnung for s in structures}
    rules: dict[str, Rule] = {}
    for concept in concepts:
        codes = list(dict.fromkeys(e.code for e in concept.body.lbs if e.code in names))
        if not codes:
            continue
        rid = rule_id(concept.record_key)
        if rid in rules:
            raise ValueError(f"two concepts derive the row id {rid!r}")
        rules[rid] = Rule.model_validate(
            {
                "id": rid,
                "concept_key": concept.record_key,
                "title": f"{concept.body.number} {concept.body.title}",
                "when": _when(concept, by_code),
                "lbs": codes,
                "concept": {
                    "meter_purposes": sorted({m.purpose for m in concept.body.meters}),
                    "components": sorted({c.kind for c in concept.body.components}),
                },
                "status": "derived",
                "provenance": {
                    "sources": [
                        concept.record_key,
                        *(f"LBS {code} {names[code]}" for code in codes),
                    ]
                },
            }
        )
    return [rules[rid] for rid in sorted(rules)]
