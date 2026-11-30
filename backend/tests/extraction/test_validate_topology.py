"""MKC-28 rule (d) on the topologies of the user-verified truth sheet (MKC-25,
`backend/data/go_no_go/truth.yaml`) with the codes Berlin prints for them: a correct draft
draws no `topology_lbs_mismatch`.

- Concept 11 (p. 31): two meters at the grid connection, `Z` and `Zsv`, each its own bundle;
  Berlin states `...026` (one MeLo): each root's part fits it.
- Concept 4.2 (p. 19): a cascade; the Abgrenzung meter Z3 is the Differenzmessung of
  `...167` / `...159`, whatever directions a read gives it.
"""

from typing import Any

from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.validate import topology_warnings
from mkc.reference.lbs import load_lbs

STRUCTURES = {s.code: s for s in load_lbs()}


def meter(label: str, purpose: str, directions: list[str], upstream: str | None) -> dict[str, Any]:
    return {"label": label, "purpose": purpose, "directions": directions, "upstream": upstream}


def draft(meters: list[dict[str, Any]], components: list[dict[str, Any]], *codes: str) -> Any:
    return MesskonzeptDraft.model_validate({
        "operator": "stromnetz-berlin", "number": "x", "title": "t", "applications": [],
        "meters": meters, "components": components, "footnotes": [],
        "source": {"document": "d", "page": 1},
        "lbs": [{"code": c, "provenance": "stated", "rationale": "printed"} for c in codes],
    })  # fmt: skip


CONCEPT_11 = (
    [meter("Z", "Bezug", ["Bezug"], None), meter("Zsv", "sVE", ["Bezug"], None)],
    [{"kind": "SE", "attached_to": "Zsv"}, {"kind": "SV", "attached_to": "Zsv"}],
)


def test_two_bundles_at_the_grid_connection_fit_their_code() -> None:
    assert topology_warnings(draft(*CONCEPT_11, "9992000000026"), STRUCTURES) == []


def test_two_bundles_that_fit_no_stated_code_are_flagged() -> None:
    found = topology_warnings(draft(*CONCEPT_11, "9992000000133"), STRUCTURES)
    assert [f["code"] for f in found] == ["topology_lbs_mismatch"]


def cascade(z3_directions: list[str]) -> Any:
    both = ["Bezug", "Einspeisung"]
    meters = [
        meter("Z1", "Zweirichtung", both, None),
        meter("Z3", "Abgrenzung", z3_directions, "Z1"),
        meter("Z2a", "Erzeugung", ["Einspeisung"], "Z1"),
        meter("Z2b", "Erzeugung", ["Einspeisung"], "Z3"),
    ]
    components = [{"kind": "S", "attached_to": "Z1"}] + [
        {"kind": k, "attached_to": z} for z in ("Z2a", "Z2b") for k in ("WR", "G", "B")
    ]
    return draft(meters, components, "9992000000167", "9992000000159")


def test_a_cascade_fits_its_codes_whatever_the_abgrenzung_meter_reads() -> None:
    for directions in (["Bezug"], ["Einspeisung"], ["Bezug", "Einspeisung"]):
        assert topology_warnings(cascade(directions), STRUCTURES) == [], directions
