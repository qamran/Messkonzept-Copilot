"""MKC-572.5: coverage gap tests for the advisor's rule derivation, rules file and CLI.

- `derive`: a stated structure without an Erzeugung MaLo says nothing on the feed-in, so it
  neither decides it alone nor vetoes another stated structure's "surplus".
- `load_rules_file`: a file that is not YAML, or is missing, is a `RulesFileError` naming it.
- `cli.page_texts`: the text of each asked page; a page the document lacks is left out.

No model, database or network call.
"""

from pathlib import Path

import pytest

from mkc.advisor.derive import derive_rules
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import C2, concept
from tests.extraction.conftest import make_pdf

STRUCTURES = load_lbs()
SURPLUS = "9992000000042"
"""Required Verbrauch MaLo next to an Erzeugung MaLo: decides "surplus" (test_derive)."""


def _no_generation_code() -> str:
    """A Codeliste structure with no Erzeugung MaLo at all (a pure consumption site)."""
    return next(
        s.code
        for s in STRUCTURES
        if any(o.objekt == "MaLo" for o in s.objects)
        and not any(o.objekt == "MaLo" and o.richtung == "Erzeugung" for o in s.objects)
    )


def test_a_structure_without_generation_does_not_decide_the_feed_in() -> None:
    meters = C2.body.model_dump()["meters"]
    parts = [("G", "Z1"), ("WR", "Z1")]
    code = _no_generation_code()
    alone = concept(321, "21", "Alone", meters, parts, [(code, "stated")])
    with_surplus = concept(
        322, "22", "WithSurplus", meters, parts, [(code, "stated"), (SURPLUS, "stated")]
    )

    rules = {r.concept_key: r for r in derive_rules([alone, with_surplus], STRUCTURES)}

    assert rules[alone.concept_key].when.feed_in is None
    assert rules[with_surplus.concept_key].when.feed_in == "surplus", "no veto"


# --- the rules file --------------------------------------------------------------------------


def test_a_rules_file_that_is_no_yaml_is_a_rules_file_error(tmp_path: Path) -> None:
    from mkc.advisor.rules import RulesFileError, load_rules_file

    path = tmp_path / "rules.yaml"
    path.write_text("rules: [\n  - {id: a\n", encoding="utf-8")
    with pytest.raises(RulesFileError) as caught:
        load_rules_file(path)
    assert str(caught.value).startswith(f"{path}: ")


def test_a_missing_rules_file_is_a_rules_file_error(tmp_path: Path) -> None:
    from mkc.advisor.rules import RulesFileError, load_rules_file

    path = tmp_path / "missing.yaml"
    with pytest.raises(RulesFileError, match=r"missing.yaml"):
        load_rules_file(path)


# --- the CLI's page texts --------------------------------------------------------------------


def test_page_texts_reads_each_page_and_skips_a_missing_one() -> None:
    from mkc.advisor.cli import page_texts

    pdf = make_pdf([["Messkonzept 1", "Bezug"], ["Messkonzept 2", "Einspeisung"]])

    texts = page_texts(pdf, [2, 5, 1])

    assert texts == {2: "Messkonzept 2\nEinspeisung", 1: "Messkonzept 1\nBezug"}
