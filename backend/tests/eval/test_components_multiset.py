"""MKC-31 (development agent): components are compared as a multiset (coordinator ruling after
the mutation pass, decision 107 (7)). The gold records `WR` wherever it is drawn (decision 102
(13), rule B), so two inverters on one meter against one read is a miss. Meters stay a set:
repeated identical labels are recorded once (decision 102 (20), 6.1).
"""

from tests.eval.bench import Z1, Z2, concept, meter, module

WR_ON_Z1 = {"kind": "WR", "attached_to": "Z1"}


def components(gold: list[dict[str, str]], predicted: list[dict[str, str]]) -> tuple[int, ...]:
    field = (
        module("metrics")
        .score_concept(concept("2.2", components=gold), concept("2.2", components=predicted))
        .fields["components"]
    )
    return field.tp, field.fp, field.fn


def test_two_inverters_against_one_is_a_miss() -> None:
    assert components([WR_ON_Z1, WR_ON_Z1], [WR_ON_Z1]) == (1, 0, 1)


def test_one_inverter_too_many_is_a_false_positive() -> None:
    assert components([WR_ON_Z1], [WR_ON_Z1, WR_ON_Z1]) == (1, 1, 0)


def test_the_same_count_is_an_exact_match() -> None:
    gold = concept("2.2", components=[WR_ON_Z1, WR_ON_Z1])
    predicted = concept("2.2", components=[{"kind": "WR", "attached_to": "Z 1"}, WR_ON_Z1])
    assert module("metrics").score_concept(gold, predicted).exact is True


def test_repeated_meter_labels_stay_one_fact() -> None:
    gold = concept("6.1", meters=[dict(Z1), dict(Z2)], components=[])
    twice = concept(
        "6.1", meters=[dict(Z1), dict(Z2), meter("Z2", "Erzeugung", ["Einspeisung"], "Z1")],
        components=[],
    )  # fmt: skip
    meters = module("metrics").score_concept(gold, twice).fields["meters"]
    assert (meters.tp, meters.fp, meters.fn) == (2, 0, 0)
