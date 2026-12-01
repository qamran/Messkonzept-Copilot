"""MKC-31 (feature 45): E1 over a set of gold keys, and the naive baseline of MKC-22.

Coordinator ruling 2: a gold key without a draft (a failed extraction) is a miss, not an
exclusion; the report shows both set sizes. E1 also reports the naive pdftotext baseline
(`mkc.extraction.naive`, decision 77), which reads only the LBS table: its score is the
`lbs` field against the gold's stated codes.
"""

from typing import Any

import pytest

from tests.eval.bench import (
    CASCADE_A,
    CASCADE_B,
    G_ON_Z2,
    GENERATION,
    as_extracted,
    concept,
    key,
    module,
    stated,
)
from tests.extraction.synthetic import lbs_table_pdf


def gold_three() -> dict[str, dict[str, Any]]:
    return {
        key("4.4"): concept("4.4", lbs=[stated(CASCADE_A), stated(CASCADE_B)]),
        key("5.1"): concept("5.1"),
        key("7.1"): concept("7.1"),
    }


def test_a_failed_extraction_is_a_miss_not_an_exclusion() -> None:
    gold = gold_three()
    drafts = {
        key("4.4"): as_extracted(gold[key("4.4")]),
        key("7.1"): as_extracted(concept("7.1", components=[dict(G_ON_Z2)])),
    }
    result = module("e1").score_e1(gold, drafts)
    assert result.set_sizes == {"gold": 3, "drafted": 2}
    assert result.summary.count == 3
    assert result.summary.exact_match == pytest.approx(1 / 3)
    components = result.summary.fields["components"]
    assert (components.tp, components.fp, components.fn) == (3, 0, 3)
    assert components.recall == 0.5
    meters = result.summary.fields["meters"]
    assert meters.recall == pytest.approx(4 / 6)
    assert meters.precision == 1.0


def test_every_gold_key_is_a_case_with_pass_or_fail() -> None:
    """Decision 55: reports store pass or fail per case, not only averages."""
    gold = gold_three()
    drafts = {
        key("4.4"): as_extracted(gold[key("4.4")]),
        key("7.1"): as_extracted(concept("7.1", components=[dict(G_ON_Z2)])),
    }
    cases = {c.key: c for c in module("e1").score_e1(gold, drafts).cases}
    assert set(cases) == set(gold)
    assert (cases[key("4.4")].drafted, cases[key("4.4")].passed) == (True, True)
    assert (cases[key("5.1")].drafted, cases[key("5.1")].passed) == (False, False)
    assert (cases[key("7.1")].drafted, cases[key("7.1")].passed) == (True, False)


def test_drafts_of_keys_outside_the_gold_are_ignored() -> None:
    """A dev key drafted in the same run is not part of a test report."""
    gold = {key("5.1"): concept("5.1")}
    drafts = {key("5.1"): as_extracted(concept("5.1")), key("5"): as_extracted(concept("5"))}
    result = module("e1").score_e1(gold, drafts)
    assert result.set_sizes == {"gold": 1, "drafted": 1}
    assert [c.key for c in result.cases] == [key("5.1")]
    assert result.summary.exact_match == 1.0


def test_no_draft_at_all_scores_zero() -> None:
    result = module("e1").score_e1(gold_three(), {})
    assert result.set_sizes == {"gold": 3, "drafted": 0}
    assert result.summary.exact_match == 0.0
    assert result.summary.fields["meters"].recall == 0.0


def test_the_naive_baseline_reads_the_lbs_table() -> None:
    """The synthetic Berlin LBS table (MKC-22): `naive_tables` pairs 4.4's two codes and
    7.1's code, and loses 5.1's (its concept cell wraps over three lines)."""
    found = module("e1").naive_lbs(lbs_table_pdf(), "stromnetz-berlin")
    assert found[key("4.4")] == {CASCADE_A, CASCADE_B}
    assert found[key("7.1")] == {GENERATION}
    assert not found.get(key("5.1"))


def test_the_baseline_is_scored_on_the_lbs_field_of_the_gold_keys() -> None:
    e1 = module("e1")
    found = e1.naive_lbs(lbs_table_pdf(), "stromnetz-berlin")
    lbs = e1.score_lbs(gold_three(), found)
    assert (lbs.tp, lbs.fp, lbs.fn) == (3, 0, 1)
    assert lbs.recall == 0.75
    assert lbs.precision == 1.0


def test_the_baseline_counts_a_wrong_code_as_a_false_positive() -> None:
    gold = {key("7.1"): concept("7.1", lbs=[stated(CASCADE_A)])}
    lbs = module("e1").score_lbs(gold, {key("7.1"): {GENERATION}, key("7"): {GENERATION}})
    assert (lbs.tp, lbs.fp, lbs.fn) == (0, 1, 1)
    assert lbs.precision == 0.0
    assert lbs.recall == 0.0
