"""MKC-37 mutation pass (test agent): matcher cases no earlier test pinned.

- a battery that is not present has no inverter, whatever the facts say;
- a rule's `no_meter_purposes` excludes a concept that draws such a meter;
- `lbs_code` is the concept's first code that a satisfied rule names, not its first code.
- a concept with rows of its own is never matched by a general row;
- concept numbers sort naturally (9 before 10).
"""

from mkc.advisor.match import match
from mkc.advisor.rules import Rule
from tests.advisor.scenarios import (
    C2,
    C3,
    CATALOGUE,
    ERZEUGUNG_GEMESSEN,
    ERZEUGUNG_UNGEMESSEN,
    OPERATOR,
    VERBRAUCH,
    concept,
    facts,
    pv,
    rule,
)


def test_an_absent_battery_has_no_inverter() -> None:
    shared = rule("gemeinsam", {"battery_inverter": "shared"}, [VERBRAUCH])
    absent = facts(battery={"present": False, "inverter": "shared"})
    present = facts(battery={"present": True, "inverter": "shared"})

    assert match(absent, OPERATOR, rules=[shared], concepts=CATALOGUE).status == "none"
    assert match(present, OPERATOR, rules=[shared], concepts=CATALOGUE).status == "match"


def test_no_meter_purposes_excludes_a_drawn_meter() -> None:
    both = [ERZEUGUNG_UNGEMESSEN, ERZEUGUNG_GEMESSEN]
    without = rule(
        "ohne-erzeugungszaehler", {"pv": True}, both, {"no_meter_purposes": ["Erzeugung"]}
    )

    result = match(facts(pv=pv()), OPERATOR, rules=[without], concepts=[C2, C3])

    assert [c.number for c in result.candidates] == ["2"]


def test_lbs_code_is_the_code_the_rule_names() -> None:
    two_codes = concept(
        401,
        "9",
        "Zwei Codes",
        C2.body.model_dump()["meters"],
        [("G", "Z1")],
        [(VERBRAUCH, "stated"), (ERZEUGUNG_UNGEMESSEN, "inferred")],
    )
    named = rule("pv-zweiter-code", {"pv": True}, [ERZEUGUNG_UNGEMESSEN])

    top = match(facts(pv=pv()), OPERATOR, rules=[named], concepts=[two_codes]).candidates[0]

    assert (top.lbs_code, top.lbs_provenance) == (ERZEUGUNG_UNGEMESSEN, "inferred")


def test_a_concept_with_own_rows_ignores_general_rows() -> None:
    general = rule("pv-allgemein", {"pv": True}, [ERZEUGUNG_UNGEMESSEN])

    def own(status: str) -> Rule:
        return rule("c2-eigen", {"pv": True}, [ERZEUGUNG_UNGEMESSEN], status=status).model_copy(
            update={"concept_key": C2.concept_key}
        )

    held = match(facts(pv=pv()), OPERATOR, rules=[own("derived"), general], concepts=[C2])
    pending = match(facts(pv=pv()), OPERATOR, rules=[own("needs_review"), general], concepts=[C2])

    assert (held.status, [c.number for c in held.candidates]) == ("match", ["2"])
    assert [r.id for r in held.candidates[0].rules] == ["c2-eigen"]
    assert (pending.status, pending.candidates) == ("none", [])
    assert pending.pending_review == [C2.concept_key]


def test_concept_numbers_sort_naturally() -> None:
    nine = concept(
        409, "9", "Neun", C2.body.model_dump()["meters"], [("G", "Z1")], [(VERBRAUCH, "stated")]
    )
    ten = concept(
        410, "10", "Zehn", C2.body.model_dump()["meters"], [("G", "Z1")], [(VERBRAUCH, "stated")]
    )
    both = rule("pv-verbrauch", {"pv": True}, [VERBRAUCH])

    result = match(facts(pv=pv()), OPERATOR, rules=[both], concepts=[ten, nine])

    assert [c.number for c in result.candidates] == ["9", "10"]
