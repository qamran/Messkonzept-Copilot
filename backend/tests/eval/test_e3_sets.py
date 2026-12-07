"""MKC-39 (feature 56, design 11.4 E3): the E3 scenario set and its check.

Coordinator rulings (lane B, wave 11, 03.12.2026): about 25 scenarios per operator (Berlin and
SachsenNetze), the split marked per scenario; each with the site facts, the expected concept,
the expected LBS code and its provenance, the expected follow-up questions where relevant, and
`source: derived|drafted`. Only Berlin has approved catalogue records; SachsenNetze expected
answers are `drafted` unless derived from verified gold. The second model's cross-check of the
drafted answers and the user's verification run in MKC-365, so a drafted scenario without a
cross-check is a sound one. A set check validates the file, like `mkc.eval.e8_sets.check_set`.

Pinned interface, `mkc.eval.e3_sets`:

- `SETS_DIR` is the repo's `eval/e3/`; one file per operator, `<operator>.yaml`;
  `OPERATORS` is every operator of `operators.yaml` (MKC-535, ruling A2-16-4). The repo-set
  tests check the operators that have a set file; Berlin and SachsenNetze must have one, NEW
  Netz's comes with MKC-365.
- The file: `set: e3`, `operator: <id>`, `scenarios: [...]`. One scenario: `id`, `split`
  (`dev` or `test`), `text` (the synthetic site description, German), `facts` (the
  `SiteFacts` fields without `operator_id`), `expected` (`concept`: the concept number as
  printed, or null when no confirmed concept is expected; `lbs`: the expected LBS code, or
  null; `lbs_provenance`: `stated` or `inferred`, set with `lbs`; `questions`: the fact keys
  the advisor should ask, default `[]`), `source` (`derived` or `drafted`), `derived_from`
  (what a derived answer follows from: record keys, rule ids or gold keys; default `[]`),
  `check` (the second model's expected answer, optional) and `verified` (the user's,
  optional), both in the shape of `expected`.
- `load_set(path) -> ScenarioSet` (`.operator`, `.scenarios`); each loaded scenario's
  `.facts` is a `SiteFacts` whose `operator_id` is the set's operator. A file of the wrong
  shape raises `ValueError` (a pydantic `ValidationError` is one). `scenario.truth` is
  `verified` when set, else `expected`.
- `check_set(scenario_set) -> list[str]`: the structural problems, each naming the scenario id
  (or the split); empty when sound. It does not restrict the operator (the tests' synthetic
  operator passes); the repo-set tests below pin the two real ones.
- `disagreements(scenario_set) -> list[scenario]`: the drafted scenarios whose cross-check
  differs from the expected answer and which the user has not verified (MKC-355's form).

A bad value may be refused by `load_set` (`ValueError`) or reported by `check_set`; the tests
accept either.
"""

import importlib
import textwrap
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
GOLD_SPLIT = ROOT / "backend" / "data" / "gold_split.yaml"
WITH_SETS = ("stromnetz-berlin", "sachsennetze")
"""The operators whose set file is committed (MKC-39); NEW Netz's comes with MKC-365."""


def _sets() -> ModuleType:
    """Imported per test, so a missing module fails each test, not the collection."""
    return importlib.import_module("mkc.eval.e3_sets")


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "set.yaml"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def _load(tmp_path: Path, text: str) -> Any:
    return _sets().load_set(_write(tmp_path, text))


def _problems(tmp_path: Path, text: str) -> list[str] | None:
    """The check's problems, or None when `load_set` refused the file (`ValueError`)."""
    sets = _sets()
    try:
        loaded = sets.load_set(_write(tmp_path, text))
    except ValueError:
        return None
    return list(sets.check_set(loaded))


def _refused(tmp_path: Path, text: str, *names: str) -> None:
    problems = _problems(tmp_path, text)
    if problems is None:
        return
    assert problems, "the check must refuse this set"
    joined = "\n".join(problems)
    for name in names:
        assert name in joined, (name, problems)


HEAD = """\
set: e3
operator: musterstadt-netz
scenarios:
"""

DEV = """\
  - id: d1
    split: dev
    text: Einfamilienhaus ohne PV-Anlage.
    facts: {}
    expected: {concept: "1", lbs: "9992000000026", lbs_provenance: stated}
    source: derived
    derived_from: ["musterstadt-netz:1"]
"""

TEST = """\
  - id: t1
    split: test
    text: Haus mit PV-Anlage, 9,5 kWp, Überschusseinspeisung, eigener Erzeugungszähler.
    facts: {pv: {kwp: 9.5, feed_in: surplus, generation_metered: true}}
    expected: {concept: "3", lbs: "9992000000133", lbs_provenance: inferred}
    source: derived
    derived_from: ["musterstadt-netz:3", "pv-erzeugungszaehler"]
"""

SOUND = HEAD + DEV + TEST


def _with(extra: str) -> str:
    return SOUND + textwrap.indent(textwrap.dedent(extra), "  ")


# --- loading ------------------------------------------------------------------------------


def test_a_sound_set_loads_and_passes_the_check(tmp_path: Path) -> None:
    loaded = _load(tmp_path, SOUND)

    assert loaded.operator == "musterstadt-netz"
    assert [s.id for s in loaded.scenarios] == ["d1", "t1"]
    assert _sets().check_set(loaded) == []


def test_a_loaded_scenario_has_its_facts_and_expected_answer(tmp_path: Path) -> None:
    from mkc.advisor.facts import SiteFacts

    t1 = _load(tmp_path, SOUND).scenarios[1]

    assert isinstance(t1.facts, SiteFacts)
    assert t1.facts.operator_id == "musterstadt-netz"
    assert t1.facts.pv is not None and t1.facts.pv.generation_metered is True
    assert t1.split == "test"
    assert t1.source == "derived"
    assert t1.derived_from == ["musterstadt-netz:3", "pv-erzeugungszaehler"]
    assert t1.expected.concept == "3"
    assert t1.expected.lbs == "9992000000133"
    assert t1.expected.lbs_provenance == "inferred"
    assert list(t1.expected.questions) == []
    assert t1.truth == t1.expected


def test_the_users_answer_wins_over_the_expected_one(tmp_path: Path) -> None:
    text = _with(
        """\
        - id: t2
          split: test
          text: Haus mit Wärmepumpe nach Modul 2.
          facts: {sve: [{type: heat_pump, modul14a: 2}]}
          expected: {concept: "6", lbs: "9992000000076", lbs_provenance: stated}
          source: drafted
          check: {concept: "5", lbs: "9992000000068", lbs_provenance: stated}
          verified: {concept: "5", lbs: "9992000000068", lbs_provenance: stated}
        """
    )
    t2 = _load(tmp_path, text).scenarios[2]

    assert t2.truth.concept == "5"
    assert t2.truth.lbs == "9992000000068"


def test_expected_questions_are_fact_keys(tmp_path: Path) -> None:
    text = _with(
        """\
        - id: t2
          split: test
          text: Haus mit PV-Anlage, ob ein Erzeugungszähler da ist, ist offen.
          facts: {pv: {kwp: 9.5, feed_in: surplus}, unknown: [pv.generation_metered]}
          expected: {concept: null, lbs: null, questions: [pv.generation_metered]}
          source: drafted
        """
    )
    loaded = _load(tmp_path, text)

    assert list(loaded.scenarios[2].expected.questions) == ["pv.generation_metered"]
    assert loaded.scenarios[2].expected.concept is None
    assert _sets().check_set(loaded) == []


def test_a_file_of_the_wrong_shape_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        _load(tmp_path, "- just a list\n")
    with pytest.raises(ValueError):
        _load(tmp_path, "set: e3\nscenarios: []\n")  # no operator


def test_facts_that_are_not_site_facts_are_refused(tmp_path: Path) -> None:
    text = _with(
        """\
        - id: t2
          split: test
          text: Haus mit Batterie.
          facts: {battery: {present: maybe}}
          expected: {concept: null, lbs: null}
          source: drafted
        """
    )
    _refused(tmp_path, text, "t2")


# --- the check ----------------------------------------------------------------------------


def test_a_drafted_scenario_without_a_cross_check_is_sound(tmp_path: Path) -> None:
    """The second model's cross-check runs in MKC-365 (coordinator ruling 1)."""
    text = _with(
        """\
        - id: t2
          split: test
          text: Haus mit Volleinspeisung, 7 kWp.
          facts: {pv: {kwp: 7, feed_in: full}}
          expected: {concept: "7", lbs: "9992000000034", lbs_provenance: stated}
          source: drafted
        """
    )
    assert _problems(tmp_path, text) == []


def test_duplicate_ids_are_refused(tmp_path: Path) -> None:
    text = HEAD + DEV + TEST + TEST.replace("Erzeugungszähler.", "Zähler.")
    _refused(tmp_path, text, "t1")


def test_a_split_other_than_dev_or_test_is_refused(tmp_path: Path) -> None:
    _refused(tmp_path, SOUND.replace("split: test", "split: train"), "t1")


def test_an_unknown_source_is_refused(tmp_path: Path) -> None:
    _refused(tmp_path, HEAD + DEV + TEST.replace("source: derived", "source: guessed"), "t1")


def test_a_derived_answer_names_what_it_follows_from(tmp_path: Path) -> None:
    text = SOUND.replace('    derived_from: ["musterstadt-netz:3", "pv-erzeugungszaehler"]\n', "")
    _refused(tmp_path, text, "t1")


def test_an_lbs_code_with_a_wrong_check_digit_is_refused(tmp_path: Path) -> None:
    _refused(tmp_path, SOUND.replace('lbs: "9992000000133"', 'lbs: "9992000000134"'), "t1")


def test_a_concept_without_its_lbs_code_is_refused(tmp_path: Path) -> None:
    text = SOUND.replace(
        '{concept: "3", lbs: "9992000000133", lbs_provenance: inferred}',
        '{concept: "3", lbs: null}',
    )
    _refused(tmp_path, text, "t1")


def test_an_lbs_code_without_a_concept_is_refused(tmp_path: Path) -> None:
    text = SOUND.replace(
        '{concept: "3", lbs: "9992000000133", lbs_provenance: inferred}',
        '{concept: null, lbs: "9992000000133", lbs_provenance: inferred}',
    )
    _refused(tmp_path, text, "t1")


def test_an_lbs_code_needs_its_provenance(tmp_path: Path) -> None:
    text = SOUND.replace(", lbs_provenance: inferred}", "}")
    _refused(tmp_path, text, "t1")


def test_a_provenance_other_than_stated_or_inferred_is_refused(tmp_path: Path) -> None:
    _refused(tmp_path, SOUND.replace("lbs_provenance: inferred", "lbs_provenance: guessed"), "t1")


def test_an_expected_question_that_is_no_fact_key_is_refused(tmp_path: Path) -> None:
    text = SOUND.replace(
        "lbs_provenance: inferred}", "lbs_provenance: inferred, questions: [pv.colour]}"
    )
    _refused(tmp_path, text, "t1")


def test_an_expected_question_names_a_fact_the_site_leaves_open(tmp_path: Path) -> None:
    """The advisor asks only facts listed in `facts.unknown` (MKC-315); a question about a
    fact the scenario states can never be asked."""
    text = SOUND.replace(
        "lbs_provenance: inferred}", "lbs_provenance: inferred, questions: [battery.inverter]}"
    )
    _refused(tmp_path, text, "t1")


def test_a_cross_check_with_a_bad_lbs_code_is_refused(tmp_path: Path) -> None:
    text = _with(
        """\
        - id: t2
          split: test
          text: Haus mit Volleinspeisung, 7 kWp.
          facts: {pv: {kwp: 7, feed_in: full}}
          expected: {concept: "7", lbs: "9992000000034", lbs_provenance: stated}
          source: drafted
          check: {concept: "7", lbs: "123", lbs_provenance: stated}
        """
    )
    _refused(tmp_path, text, "t2")


def test_an_empty_text_is_refused(tmp_path: Path) -> None:
    text = SOUND.replace(
        "text: Haus mit PV-Anlage, 9,5 kWp, Überschusseinspeisung, eigener Erzeugungszähler.",
        'text: "  "',
    )
    _refused(tmp_path, text, "t1")


def test_an_empty_test_split_is_refused(tmp_path: Path) -> None:
    _refused(tmp_path, HEAD + DEV, "test")


def test_an_empty_dev_split_is_refused(tmp_path: Path) -> None:
    _refused(tmp_path, HEAD + TEST, "dev")


def test_a_test_scenario_with_a_dev_scenarios_text_is_refused(tmp_path: Path) -> None:
    text = SOUND.replace(
        "text: Haus mit PV-Anlage, 9,5 kWp, Überschusseinspeisung, eigener Erzeugungszähler.",
        "text: Einfamilienhaus ohne PV-Anlage.",
    )
    _refused(tmp_path, text, "t1")


def test_a_test_scenario_with_a_dev_scenarios_facts_is_refused(tmp_path: Path) -> None:
    """A leak from dev to test: the same site under another wording."""
    text = SOUND.replace(
        "facts: {pv: {kwp: 9.5, feed_in: surplus, generation_metered: true}}", "facts: {}"
    )
    _refused(tmp_path, text, "t1")


# --- disagreements (MKC-355's form, MKC-365) -----------------------------------------------


def test_disagreements_are_the_unverified_drafted_scenarios_whose_check_differs(
    tmp_path: Path,
) -> None:
    text = _with(
        """\
        - id: agree
          split: test
          text: Haus mit Volleinspeisung, 7 kWp.
          facts: {pv: {kwp: 7, feed_in: full}}
          expected: {concept: "7", lbs: "9992000000034", lbs_provenance: stated}
          source: drafted
          check: {concept: "7", lbs: "9992000000034", lbs_provenance: stated}
        - id: differ
          split: test
          text: Haus mit Wärmepumpe nach Modul 2.
          facts: {sve: [{type: heat_pump, modul14a: 2}]}
          expected: {concept: "6", lbs: "9992000000076", lbs_provenance: stated}
          source: drafted
          check: {concept: "5", lbs: "9992000000068", lbs_provenance: stated}
        - id: settled
          split: test
          text: Haus mit Wärmepumpe nach Modul 2 und Wallbox.
          facts: {sve: [{type: heat_pump, modul14a: 2}, {type: wallbox, modul14a: 2}]}
          expected: {concept: "6", lbs: "9992000000076", lbs_provenance: stated}
          source: drafted
          check: {concept: "5", lbs: "9992000000068", lbs_provenance: stated}
          verified: {concept: "5", lbs: "9992000000068", lbs_provenance: stated}
        - id: unchecked
          split: test
          text: Haus mit PV-Anlage und Speicher.
          facts: {pv: {kwp: 8, feed_in: surplus}, battery: {present: true, inverter: shared}}
          expected: {concept: "4", lbs: "9992000000042", lbs_provenance: stated}
          source: drafted
        """
    )
    loaded = _load(tmp_path, text)

    assert _sets().check_set(loaded) == []
    assert [s.id for s in _sets().disagreements(loaded)] == ["differ"]


# --- the committed set (eval/e3/) ----------------------------------------------------------


def _repo_sets() -> dict[str, Any]:
    """The committed set of each operator that has one (MKC-535, ruling A2-16-4)."""
    from mkc.extraction.operators import load_operators

    sets = _sets()
    assert set(sets.OPERATORS) == set(load_operators())
    assert sets.SETS_DIR == ROOT / "eval" / "e3"
    found = {
        op: sets.load_set(sets.SETS_DIR / f"{op}.yaml")
        for op in sets.OPERATORS
        if (sets.SETS_DIR / f"{op}.yaml").is_file()
    }
    assert set(WITH_SETS) <= set(found), sorted(found)
    return found


def _gold_keys() -> set[str]:
    data = yaml.safe_load(GOLD_SPLIT.read_text(encoding="utf-8"))
    return {key for values in data.values() if isinstance(values, list) for key in values}


def test_the_repo_has_one_sound_set_per_operator() -> None:
    for operator, loaded in _repo_sets().items():
        assert loaded.operator == operator
        assert _sets().check_set(loaded) == [], operator


def test_each_operator_has_about_25_scenarios_in_both_splits() -> None:
    for operator, loaded in _repo_sets().items():
        dev = [s for s in loaded.scenarios if s.split == "dev"]
        test = [s for s in loaded.scenarios if s.split == "test"]
        assert 20 <= len(loaded.scenarios) <= 30, (operator, len(loaded.scenarios))
        assert len(dev) >= 10 and len(test) >= 10, (operator, len(dev), len(test))


def test_berlin_has_derived_answers_from_its_own_records_or_rules() -> None:
    berlin = _repo_sets()["stromnetz-berlin"]
    derived = [s for s in berlin.scenarios if s.source == "derived"]

    assert derived, "Berlin has approved records: some expected answers are derived"
    for scenario in derived:
        assert all(d.startswith("stromnetz-berlin") for d in scenario.derived_from), scenario.id


def test_a_derived_sachsen_answer_follows_from_its_gold() -> None:
    """SachsenNetze has no approved records: its answers are drafted unless derived from
    verified gold (coordinator ruling 2)."""
    gold = _gold_keys()
    for scenario in _repo_sets()["sachsennetze"].scenarios:
        if scenario.source == "derived":
            assert scenario.derived_from, scenario.id
            assert set(scenario.derived_from) <= gold, (scenario.id, scenario.derived_from)


def test_the_committed_sets_expect_concepts_of_their_own_operator() -> None:
    """Each expected concept, with its operator, is a key of the gold split
    (`<operator>:<number>`, the number as the gold key writes it: `3.3`, `2-2a`), so the set
    names concepts the operator's catalogue has."""
    gold = _gold_keys()
    for operator, loaded in _repo_sets().items():
        for scenario in loaded.scenarios:
            concept = scenario.expected.concept
            if concept is not None:
                assert f"{operator}:{concept}" in gold, (operator, scenario.id, concept)
