"""MKC-31 mutation pass (test agent): tests that kill the real gaps among the survivors in
`mkc.eval.metrics`, `e1`, `e2` and `e9`. Each names its mutant(s); all pass on the code as
built (`9978268`).

Also the coordinator's targeted check: the real E1 report of run 2 has FP 0 in every field.
These tests show that an entry a draft has and the gold lacks (a real-shaped extra meter,
component, footnote, application, code) is counted as a false positive, per concept and in
the summary, and that it fails the exact match.
"""

from typing import Any

import pytest

from mkc.eval import e1, e2, e9, metrics
from tests.eval.bench import (
    CASCADE_A,
    FOOTNOTE_1,
    FOOTNOTE_2,
    GENERATION,
    NO_GENERATION_METER,
    Z1,
    as_extracted,
    concept,
    key,
    meter,
    stated,
)
from tests.eval.test_e9 import EXPECTED, turn
from tests.extraction.synthetic import lbs_table_pdf
from tests.harness.test_loop import client_for
from tests.models.fakes import ai, fake

# --- the targeted check: extras are false positives ------------------------------------------

BERLIN_62 = concept(
    "6.2",
    meters=[
        meter("vZ1", "Summenzähler", ["Bezug", "Einspeisung"], None),
        meter("Z2", "Erzeugung", ["Einspeisung"], "vZ1"),
    ],
    components=[{"kind": "G", "attached_to": "Z2"}, {"kind": "WR", "attached_to": "Z2"}],
    footnotes=[FOOTNOTE_1],
)
"""Shaped like Berlin 6.2 as drafted in run 2 (the gold has a third meter, `Z` under vZ1)."""


def extras() -> dict[str, Any]:
    body = as_extracted(BERLIN_62)
    body["meters"] = [*body["meters"], meter("Z3", "Bezug", ["Bezug"], "vZ1")]
    body["components"] = [*body["components"], {"kind": "B", "attached_to": "Z2"}]
    body["footnotes"] = [*body["footnotes"], FOOTNOTE_2]
    body["applications"] = [*body["applications"], "Speicher"]
    body["lbs"] = [*body["lbs"], stated(NO_GENERATION_METER)]
    return body


def test_every_extra_entry_is_a_false_positive() -> None:
    """Q4, Q17: the coordinator's check with a real-shaped extra in five fields."""
    score = metrics.score_concept(BERLIN_62, extras())
    for name in ("meters", "upstream", "components", "footnotes", "applications", "lbs"):
        field = score.fields[name]
        assert field.fp == 1, name
        assert field.fn == 0, name
        assert field.precision is not None and field.precision < 1.0, name
    assert score.exact is False


def test_an_extra_alone_fails_the_exact_match() -> None:
    """Q17: a draft that has every gold fact and one more is not exact."""
    body = as_extracted(BERLIN_62)
    body["components"] = [*body["components"], {"kind": "S", "attached_to": "vZ1"}]
    score = metrics.score_concept(BERLIN_62, body)
    assert all(f.fn == 0 for f in score.fields.values())
    assert score.exact is False


def test_the_summary_keeps_the_false_positives() -> None:
    """Q19: the micro-average sums `fp` too."""
    summary = metrics.aggregate([metrics.score_concept(BERLIN_62, extras())] * 2)
    assert summary.fields["components"].fp == 2
    assert summary.fields["components"].precision == pytest.approx(4 / 6)


# --- metrics --------------------------------------------------------------------------------


def test_whitespace_in_applications_and_upstream_is_ignored() -> None:
    """Q8, Q11."""
    predicted = concept(
        "5.1",
        applications=["PV-\nAnlage", "KWK-Anlage "],
        meters=[dict(Z1), meter("Z2", "Erzeugung", ["Einspeisung"], "Z 1")],
    )
    assert metrics.score_concept(concept("5.1"), predicted).exact is True


def test_no_score_gives_no_exact_match_and_no_pair_gives_zero() -> None:
    """Q20, Q25."""
    assert metrics.aggregate([]).exact_match is None
    assert metrics.aggregate([]).count == 0
    assert metrics.top_k_accuracy([], 1) == 0.0


# --- E1 baseline ----------------------------------------------------------------------------


def test_the_baseline_is_scored_against_stated_codes_only() -> None:
    """A5: an inferred code in the gold is no printed code the baseline should find."""
    inferred = {**stated(CASCADE_A), "provenance": "inferred"}
    gold = {key("7.1"): concept("7.1", lbs=[stated(GENERATION), inferred])}
    lbs = e1.score_lbs(gold, e1.naive_lbs(lbs_table_pdf(), "stromnetz-berlin"))
    assert (lbs.tp, lbs.fp, lbs.fn) == (1, 0, 0)


# --- E2 -------------------------------------------------------------------------------------


def test_a_longer_number_is_not_masked() -> None:
    """B2: only a 13-digit code is cut; a 14-digit number in the text stays whole."""
    payload = concept("5.1", footnotes=["Zählpunkt 12345678901234 bleibt."])
    masked = e2.mask_printed_codes(payload)
    assert masked["footnotes"] == ["Zählpunkt 12345678901234 bleibt."]


def test_repeated_candidates_count_once() -> None:
    """B11."""
    cases = e2.e2_cases({key("5.1"): concept("5.1", lbs=[stated(GENERATION)])})
    result = e2.run_e2(cases, lambda draft: [GENERATION, GENERATION, NO_GENERATION_METER])
    assert result.cases[0].candidates == [GENERATION, NO_GENERATION_METER]
    assert result.mean_set_size == 2.0
    assert result.top2 == 1.0


def test_the_model_is_named_once_however_many_calls() -> None:
    """B13."""
    model = fake(*(ai('{"candidates": []}') for _ in range(8)))
    infer = e2.model_infer(client_for(model))
    gold = {key(n): concept(n, lbs=[stated(GENERATION)]) for n in ("5.1", "7.1")}
    e2.run_e2(e2.e2_cases(gold), infer)
    assert len(model.seen) >= 2
    assert len(infer.models) == 1


def test_a_wiring_error_makes_no_model_call() -> None:
    """B15: Z2 hangs on a meter not drawn; code alone would still find candidates for it."""
    model = fake()
    dangling = concept("5.1", meters=[dict(Z1), meter("Z2", "Erzeugung", ["Einspeisung"], "Z9")])
    result = e2.run_e2(e2.e2_cases({key("5.1"): dangling}), e2.model_infer(client_for(model)))
    assert model.seen == []
    assert result.cases[0].candidates == []


def test_no_fitting_structure_makes_no_model_call() -> None:
    """B16: a correct wiring that fits no structure of the Codeliste needs no rationale."""
    model = fake()
    lone = concept(
        "5.1",
        meters=[meter("Z1", "Einspeisung", ["Einspeisung"], None)],
        components=[{"kind": "B", "attached_to": "Z1"}],
    )
    result = e2.run_e2(e2.e2_cases({key("5.1"): lone}), e2.model_infer(client_for(model)))
    assert model.seen == []
    assert result.cases[0].candidates == []


# --- E9 -------------------------------------------------------------------------------------


def test_steps_are_turns_not_calls() -> None:
    """N5: one turn with two tool calls is one step."""
    first, second = turn("extract_text"), turn("render_region")
    both = {**first, "tool_results": [*first["tool_results"], *second["tool_results"]]}
    t = e9.trajectory([both, turn("save_draft")], expected_tools=EXPECTED)
    assert t.steps == 2
    assert t.calls == 3
