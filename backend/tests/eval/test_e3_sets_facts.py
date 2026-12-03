"""MKC-39.1 (development agent): a scenario's facts are read strictly.

`SiteFacts` ignores a key it does not know, so a typo in a hand-written scenario
(`generation_meterd`) would silently describe another site. `load_set` refuses it, and the
fields a scenario never sets (the operator is the set's; the guards' fields).
"""

from pathlib import Path

import pytest

from mkc.eval.e3_sets import load_set

HEAD = "set: e3\noperator: musterstadt-netz\nscenarios:\n"


def scenario(facts: str) -> str:
    return (
        HEAD + "  - id: t1\n    split: test\n    text: Haus mit PV-Anlage.\n"
        f"    facts: {facts}\n"
        "    expected: {concept: null, lbs: null}\n    source: drafted\n"
    )


def load(tmp_path: Path, facts: str) -> None:
    path = tmp_path / "set.yaml"
    path.write_text(scenario(facts), encoding="utf-8")
    load_set(path)


@pytest.mark.parametrize(
    ("facts", "named"),
    [
        ("{pv: {kwp: 9.5, generation_meterd: true}}", "pv.generation_meterd"),
        ("{batery: {present: true}}", "batery"),
        ("{sve: [{type: heat_pump, modul: 2}]}", "sve.0.modul"),
    ],
)
def test_an_unknown_fact_key_is_refused(tmp_path: Path, facts: str, named: str) -> None:
    with pytest.raises(ValueError, match="t1: unknown fact keys") as error:
        load(tmp_path, facts)
    assert named in str(error.value)


@pytest.mark.parametrize("field", ["operator_id", "out_of_scope", "flagged", "unchecked"])
def test_a_scenario_does_not_set_the_operator_or_the_guards_fields(
    tmp_path: Path, field: str
) -> None:
    value = "andere-netz" if field == "operator_id" else "[]"
    with pytest.raises(ValueError, match=f"t1: facts must not set {field}"):
        load(tmp_path, f"{{{field}: {value}}}")


def test_known_keys_load(tmp_path: Path) -> None:
    load(
        tmp_path,
        "{pv: {kwp: 9.5, feed_in: surplus, generation_metered: true, several_plants: false}, "
        "battery: {present: true}, sve: [{type: wallbox, modul14a: 1}], extra_households: 0, "
        "unknown: [battery.inverter]}",
    )
