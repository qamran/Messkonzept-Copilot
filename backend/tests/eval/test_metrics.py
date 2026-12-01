"""MKC-31 (features 44 and 45, design 11.4): field-level precision and recall, exact match
per record and top-k, on hand-made fixtures.

The gold follows `gold_draft.v2`, the extractor `read_diagram.v1` (decision 102 (13), (20);
coordinator ruling 3): split footnotes, a missing `WR` and `S` drawn as a meter must show in
their own field, never sink the other fields. Whitespace is never a difference.
"""

from typing import Any

import pytest

from mkc.extraction.draft import MesskonzeptDraft
from tests.eval.bench import (
    FOOTNOTE_1,
    FOOTNOTE_2,
    G_ON_Z2,
    GENERATION,
    NO_GENERATION_METER,
    WR_ON_Z2,
    Z1,
    Z2,
    as_extracted,
    concept,
    meter,
    module,
    stated,
)

SCORED = ("title", "applications", "meters", "upstream", "components", "lbs", "footnotes")


def score(gold: dict[str, Any], predicted: dict[str, Any] | None) -> Any:
    return module("metrics").score_concept(gold, predicted)


def perfect(result: Any, *fields: str) -> None:
    for name in fields:
        field = result.fields[name]
        assert (field.fp, field.fn) == (0, 0), name
        assert field.precision == 1.0, name
        assert field.recall == 1.0, name


def test_the_fixtures_are_drafts() -> None:
    """Guard (green): the hand-made payloads are valid `MesskonzeptDraft`s."""
    MesskonzeptDraft.model_validate(concept("5.1"))
    MesskonzeptDraft.model_validate(as_extracted(concept("5.1")))


def test_an_identical_concept_is_an_exact_match() -> None:
    gold = concept("5.1")
    result = score(gold, gold)
    assert set(SCORED) <= set(result.fields)
    perfect(result, *SCORED)
    assert result.exact is True


def test_operator_source_and_rationale_are_not_scored() -> None:
    """The extractor writes the operator id and its own rationale; the gold, the printed
    operator name and the document hash. Those are no extraction errors."""
    gold = concept("5.1")
    result = score(gold, as_extracted(gold))
    perfect(result, *SCORED)
    assert result.exact is True


def test_whitespace_and_line_breaks_are_ignored() -> None:
    gold = concept("5.1")
    predicted = concept(
        "5.1",
        title="Überschusseinspeisung  mit\nErzeugungsmessung",
        footnotes=[" ".join(FOOTNOTE_1.split()), FOOTNOTE_2 + " "],
        meters=[dict(Z1), meter("Z 2", "Erzeugung", ["Einspeisung"], "Z1")],
        components=[{"kind": "WR", "attached_to": "Z 2"}, {"kind": "G", "attached_to": "Z 2"}],
    )
    result = score(gold, predicted)
    perfect(result, *SCORED)
    assert result.exact is True


def test_lists_match_in_any_order() -> None:
    gold = concept("5.1")
    predicted = concept(
        "5.1",
        applications=["KWK-Anlage", "PV-Anlage"],
        meters=[dict(Z2), dict(Z1)],
        components=[dict(G_ON_Z2), dict(WR_ON_Z2)],
        footnotes=[FOOTNOTE_2, FOOTNOTE_1],
    )
    assert score(gold, predicted).exact is True


def test_a_missing_inverter_is_a_components_miss_only() -> None:
    """Rule B (decision 102 (13)): the gold records `WR` wherever it is drawn."""
    gold = concept("5.1")
    result = score(gold, concept("5.1", components=[dict(G_ON_Z2)]))
    components = result.fields["components"]
    assert (components.tp, components.fp, components.fn) == (1, 0, 1)
    assert components.precision == 1.0
    assert components.recall == 0.5
    perfect(result, "title", "applications", "meters", "upstream", "lbs", "footnotes")
    assert result.exact is False


def test_a_sensor_drawn_as_a_meter_shows_in_meters_and_components() -> None:
    """The gold has `S` as a component on Z1; `read_diagram.v1` may draw it as a meter."""
    gold = concept(
        "5.1", components=[dict(WR_ON_Z2), dict(G_ON_Z2), {"kind": "S", "attached_to": "Z1"}]
    )
    predicted = concept("5.1", meters=[dict(Z1), dict(Z2), meter("S", "Bezug", ["Bezug"], "Z1")])
    result = score(gold, predicted)
    meters = result.fields["meters"]
    assert (meters.tp, meters.fp, meters.fn) == (2, 1, 0)
    assert meters.precision == pytest.approx(2 / 3)
    assert meters.recall == 1.0
    components = result.fields["components"]
    assert (components.tp, components.fp, components.fn) == (2, 0, 1)
    perfect(result, "title", "applications", "lbs", "footnotes")
    assert result.exact is False


def test_a_split_footnote_is_a_footnotes_miss_only() -> None:
    """Rule A: one entry per marked footnote with its `-` lines; split, it matches nothing."""
    gold = concept("5.1")
    split = [
        "*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei:",
        "- Anlagenzusammenfassungen nach KWKG",
        "- Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen",
        FOOTNOTE_2,
    ]
    result = score(gold, concept("5.1", footnotes=split))
    footnotes = result.fields["footnotes"]
    assert (footnotes.tp, footnotes.fp, footnotes.fn) == (1, 3, 1)
    assert footnotes.recall == 0.5
    assert footnotes.precision == 0.25
    perfect(result, "title", "applications", "meters", "upstream", "components", "lbs")
    assert result.exact is False


def test_precision_and_recall_of_meter_labels() -> None:
    gold = concept(
        "5.1", meters=[dict(Z1), dict(Z2), meter("Z3", "Bezug", ["Bezug"], "Z1")], components=[]
    )
    predicted = concept(
        "5.1", meters=[dict(Z1), dict(Z2), meter("Z4", "Bezug", ["Bezug"], "Z1")], components=[]
    )
    meters = score(gold, predicted).fields["meters"]
    assert (meters.tp, meters.fp, meters.fn) == (2, 1, 1)
    assert meters.precision == pytest.approx(2 / 3)
    assert meters.recall == pytest.approx(2 / 3)


def test_a_wrong_upstream_link_is_an_upstream_miss() -> None:
    gold = concept("5.1")
    predicted = concept("5.1", meters=[dict(Z1), meter("Z2", "Erzeugung", ["Einspeisung"], None)])
    result = score(gold, predicted)
    upstream = result.fields["upstream"]
    assert upstream.fn >= 1
    assert upstream.recall < 1.0
    perfect(result, "meters", "components", "applications", "lbs", "footnotes")
    assert result.exact is False


def test_lbs_is_compared_by_code() -> None:
    gold = concept("5.1", lbs=[stated(GENERATION, "mit gemessener Erzeugung")])
    predicted = concept(
        "5.1",
        lbs=[stated(GENERATION, "mit gemessener Erzeugung", "other"), stated(NO_GENERATION_METER)],
    )
    lbs = score(gold, predicted).fields["lbs"]
    assert (lbs.tp, lbs.fp, lbs.fn) == (1, 1, 0)
    assert lbs.precision == 0.5
    assert lbs.recall == 1.0


def test_a_missing_application_lowers_applications_recall() -> None:
    gold = concept("5.1")
    result = score(gold, concept("5.1", applications=["PV-Anlage"]))
    applications = result.fields["applications"]
    assert (applications.tp, applications.fp, applications.fn) == (1, 0, 1)
    assert applications.recall == 0.5
    perfect(result, "meters", "upstream", "components", "lbs", "footnotes")


def test_a_missing_draft_scores_zero_recall() -> None:
    """Coordinator ruling 2: a failed extraction is a miss, not an exclusion."""
    gold = concept("5.1")
    result = score(gold, None)
    for name in SCORED:
        field = result.fields[name]
        assert field.tp == 0, name
        assert field.fp == 0, name
        assert field.fn >= 1, name
        assert field.recall == 0.0, name
        assert field.precision is None, name
    assert result.exact is False


def test_a_field_empty_in_gold_and_draft_has_no_recall() -> None:
    gold = concept("5.1", footnotes=[])
    footnotes = score(gold, concept("5.1", footnotes=[])).fields["footnotes"]
    assert (footnotes.tp, footnotes.fp, footnotes.fn) == (0, 0, 0)
    assert footnotes.recall is None
    assert footnotes.precision is None


def test_aggregate_is_micro_averaged_over_every_gold_key() -> None:
    metrics = module("metrics")
    gold = concept("5.1")
    scores = [metrics.score_concept(gold, gold), metrics.score_concept(gold, None)]
    summary = metrics.aggregate(scores)
    assert summary.count == 2
    assert summary.exact_match == 0.5
    meters = summary.fields["meters"]
    assert (meters.tp, meters.fp, meters.fn) == (2, 0, 2)
    assert meters.recall == 0.5
    assert meters.precision == 1.0


def test_aggregate_exact_match_counts_partial_records_as_failed() -> None:
    metrics = module("metrics")
    gold = concept("5.1")
    scores = [
        metrics.score_concept(gold, gold),
        metrics.score_concept(gold, concept("5.1", components=[dict(G_ON_Z2)])),
        metrics.score_concept(gold, gold),
    ]
    summary = metrics.aggregate(scores)
    assert summary.exact_match == pytest.approx(2 / 3)
    components = summary.fields["components"]
    assert (components.tp, components.fn) == (5, 1)


def test_top_k() -> None:
    top_k = module("metrics").top_k
    ranked = ["9992000000133", "9992000000084", "9992000000042"]
    assert top_k(ranked, {"9992000000084"}, 1) is False
    assert top_k(ranked, {"9992000000084"}, 2) is True
    assert top_k(ranked, {"9992000000175", "9992000000133"}, 1) is True
    assert top_k(ranked, {"9992000000175"}, 3) is False
    assert top_k([], {"9992000000133"}, 2) is False


def test_top_k_accuracy() -> None:
    accuracy = module("metrics").top_k_accuracy
    pairs = [
        (["9992000000133", "9992000000084"], {"9992000000133"}),
        (["9992000000042", "9992000000084"], {"9992000000084"}),
        ([], {"9992000000175"}),
    ]
    assert accuracy(pairs, 1) == pytest.approx(1 / 3)
    assert accuracy(pairs, 2) == pytest.approx(2 / 3)
