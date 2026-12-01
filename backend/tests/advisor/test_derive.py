"""MKC-37, new ruling 1 (a): rule rows derived deterministically from verified data.

Pinned (`mkc.advisor.derive`, no LLM, no database):

- `derive_rules(concepts: Sequence[Concept], structures: Sequence[LbsStructure]) -> list[Rule]`:
  one `derived` rule per approved concept that has at least one LBS code in the Codeliste
  (codes outside it are dropped; a concept with none gets no rule), ordered by id; the
  same rules for the same concepts in any order.
- `lbs`: the concept's Codeliste codes. `provenance.sources` name the record key
  (`concept_key`) and every LBS code with its Bezeichnung; no model ids, no citation.
- `when`, read from the drawing (the test agent's assumption, design 9's attributes):
  `pv` = a `G` component; `battery` = a `B` component; `sve` = an `sVE` meter or an `SV` or
  `sVE` component; with PV, `generation_metered` = an `Erzeugung` meter; without PV it is
  `None`. Coordinator ruling 1 (01.12.2026, decision 109): the drawing does not decide the
  feed-in (a `Zweirichtung` meter is drawn for surplus and full feed-in alike), so `feed_in`
  comes only from the concept's stated (`provenance: stated`) Codeliste structures: "surplus"
  when, with PV, every stated structure with an Erzeugung MaLo also has a required (minimum 1)
  Verbrauch MaLo; else `None` (an optional Verbrauch MaLo, `0-1`, or no stated structure).
  `battery_inverter`, `sve_modul14a` and `extra_households` stay `None`: the
  drawing does not show them (prose, ruling 1 (b)).
- `concept`: needs the concept itself meets (its own rule never excludes it).
"""

import random

from mkc.advisor.derive import derive_rules
from mkc.advisor.match import Concept, match
from mkc.advisor.rules import Rule
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import (
    C1,
    C2,
    C3,
    C4,
    C5,
    C7,
    CATALOGUE,
    OPERATOR,
    concept,
    facts,
    pv,
)

STRUCTURES = load_lbs()
BEZEICHNUNG = {s.code: s.bezeichnung for s in STRUCTURES}


def _by_key(concepts: list[Concept]) -> dict[str, Rule]:
    """Each derived rule under the record key its sources name (exactly one)."""
    rules = derive_rules(concepts, STRUCTURES)
    found: dict[str, Rule] = {}
    for rule in rules:
        sources = " | ".join(rule.provenance.sources)
        keys = [c.concept_key for c in concepts if c.concept_key in sources]
        assert len(keys) == 1, rule.id
        found[keys[0]] = rule
    return found


def test_one_derived_rule_per_concept() -> None:
    rules = derive_rules(CATALOGUE, STRUCTURES)

    assert len(rules) == len(CATALOGUE)
    assert [r.id for r in rules] == sorted(r.id for r in rules)
    assert len({r.id for r in rules}) == len(rules)
    assert all(r.status == "derived" for r in rules)
    for rule in rules:
        assert rule.provenance.drafted_by is None
        assert rule.provenance.checked_by is None
        assert rule.provenance.citation is None
        assert rule.verified_by is None


def test_derivation_is_deterministic() -> None:
    first = derive_rules(CATALOGUE, STRUCTURES)
    rng = random.Random(37)
    for _ in range(5):
        shuffled = list(CATALOGUE)
        rng.shuffle(shuffled)
        assert derive_rules(shuffled, STRUCTURES) == first


def test_sources_name_the_record_and_the_lbs_structure() -> None:
    rules = _by_key(CATALOGUE)

    rule = rules[C3.concept_key]
    assert rule.lbs == ["9992000000133"]
    sources = " | ".join(rule.provenance.sources)
    assert C3.concept_key in sources
    assert "9992000000133" in sources
    assert BEZEICHNUNG["9992000000133"] in sources


def test_conditions_read_from_the_drawing() -> None:
    rules = _by_key(CATALOGUE)

    household = rules[C1.concept_key].when
    assert (household.pv, household.battery, household.sve) == (False, False, False)
    assert (household.feed_in, household.generation_metered) == (None, None)

    metered = rules[C3.concept_key].when
    # C3's code is inferred, so it decides nothing (ruling 1)
    assert (metered.pv, metered.feed_in, metered.generation_metered) == (True, None, True)

    surplus = rules[C2.concept_key].when
    assert (surplus.pv, surplus.feed_in, surplus.generation_metered) == (True, "surplus", False)
    assert surplus.battery is False

    assert rules[C4.concept_key].when.battery is True
    assert rules[C5.concept_key].when.sve is True
    # 9992000000034 has an optional Verbrauch MaLo (0-1): the feed-in stays open (ruling 1)
    assert rules[C7.concept_key].when.feed_in is None
    assert rules[C4.concept_key].when.feed_in == "surplus"
    for rule in rules.values():
        assert rule.when.battery_inverter is None
        assert rule.when.sve_modul14a is None
        assert rule.when.extra_households is None


def test_a_concept_meets_its_own_rule() -> None:
    rules = _by_key(CATALOGUE)
    for c in CATALOGUE:
        needs = rules[c.concept_key].concept
        purposes = {m.purpose for m in c.body.meters}
        kinds = {k.kind for k in c.body.components}
        assert set(needs.meter_purposes) <= purposes, c.concept_key
        assert set(needs.components) <= kinds, c.concept_key
        assert not set(needs.no_meter_purposes) & purposes, c.concept_key
        assert not set(needs.no_components) & kinds, c.concept_key


def test_codes_outside_the_codeliste_are_dropped() -> None:
    mixed = concept(
        301,
        "9",
        "Gemischt",
        C1.body.model_dump()["meters"],
        [],
        [
            ("9992000000999", "stated"),
            ("9992000000026", "stated"),
        ],
    )
    unknown = concept(
        302,
        "10",
        "Unbekannt",
        C1.body.model_dump()["meters"],
        [],
        [
            ("9992000000999", "stated"),
        ],
    )

    rules = derive_rules([mixed, unknown], STRUCTURES)

    assert len(rules) == 1
    assert rules[0].lbs == ["9992000000026"]


def test_derived_rules_alone_match_the_drawn_scenarios() -> None:
    rules = derive_rules(CATALOGUE, STRUCTURES)

    assert [
        c.number for c in match(facts(), OPERATOR, rules=rules, concepts=CATALOGUE).candidates
    ] == ["1"]
    metered = match(
        facts(pv=pv(generation_metered=True)), OPERATOR, rules=rules, concepts=CATALOGUE
    )
    assert [c.number for c in metered.candidates] == ["3"]
    heat_pump = facts(sve=[{"type": "heat_pump", "modul14a": 2}])
    assert [
        c.number for c in match(heat_pump, OPERATOR, rules=rules, concepts=CATALOGUE).candidates
    ] == ["5"]


def test_feed_in_comes_only_from_a_stated_structure() -> None:
    """Ruling 1: the same drawing with the stated, the inferred and the optional-Verbrauch code."""
    meters = C2.body.model_dump()["meters"]
    parts = [("G", "Z1"), ("WR", "Z1")]
    stated = concept(311, "11", "Stated", meters, parts, [("9992000000042", "stated")])
    inferred = concept(312, "12", "Inferred", meters, parts, [("9992000000042", "inferred")])
    optional = concept(313, "13", "Optional", meters, parts, [("9992000000034", "stated")])
    mixed = concept(
        314, "14", "Mixed", meters, parts,
        [("9992000000042", "stated"), ("9992000000034", "stated")],
    )  # fmt: skip

    rules = _by_key([stated, inferred, optional, mixed])

    assert rules[stated.concept_key].when.feed_in == "surplus"
    assert rules[inferred.concept_key].when.feed_in is None
    assert rules[optional.concept_key].when.feed_in is None
    assert rules[mixed.concept_key].when.feed_in is None
