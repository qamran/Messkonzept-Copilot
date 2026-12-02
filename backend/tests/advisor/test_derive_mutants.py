"""MKC-37 mutation pass (test agent): derivation cases no earlier test pinned.

- a controllable consumer is drawn as an `sVE` meter alone, or as an `SV` component alone;
- a row id has no leading or trailing dash;
- two concepts whose record keys give the same id are refused.
"""

import pytest

from mkc.advisor.derive import derive_rules, rule_id
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import HINTERSCHALTUNG, VERBRAUCH, concept, meter

STRUCTURES = load_lbs()
Z1 = meter("Z1", "Bezug", ["Bezug"])


def test_an_sve_meter_alone_is_a_controllable_consumer() -> None:
    zsv = meter("Zsv", "sVE", ["Bezug"], upstream="Z1")
    only_meter = concept(501, "1", "Zähler", [Z1, zsv], [], [(HINTERSCHALTUNG, "stated")])

    assert derive_rules([only_meter], STRUCTURES)[0].when.sve is True


def test_an_sv_component_alone_is_a_controllable_consumer() -> None:
    only_device = concept(502, "2", "Gerät", [Z1], [("SV", "Z1")], [(VERBRAUCH, "stated")])

    assert derive_rules([only_device], STRUCTURES)[0].when.sve is True


def test_a_row_id_has_no_edge_dashes() -> None:
    assert rule_id("stromnetz-berlin:3.2.") == "stromnetz-berlin-3-2"
    assert rule_id("(stromnetz-berlin:1)", "prose") == "stromnetz-berlin-1-prose"


def test_two_concepts_with_the_same_row_id_are_refused() -> None:
    dotted = concept(503, "1", "Eins", [Z1], [], [(VERBRAUCH, "stated")])
    dashed = dotted.model_copy(update={"id": 504, "concept_key": "musterstadt-netz:1."})

    with pytest.raises(ValueError, match="row id"):
        derive_rules([dotted, dashed], STRUCTURES)
