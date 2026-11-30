"""MKC-28 (decision 94): a topology against the object composition of an LBS structure.

The matcher sees only the meters, as (level, direction) pairs: level 1 is a meter at the grid
connection (`Netzübergabe`), a deeper level a meter behind another one (`Hinterschaltung` or
`Differenzmessung`). Each MeLo of the structure takes the meters of its level and direction
within its count (`anzahl`).
"""

import pytest

from mkc.reference.lbs import count_range, fits, load_lbs

BOTH = "Verbrauch & Erzeugung"
STRUCTURES = {s.code: s for s in load_lbs()}


@pytest.mark.parametrize(
    ("anzahl", "expected"),
    [("1", (1, 1)), ("0-1", (0, 1)), ("0-N", (0, None)), ("1-N", (1, None)),
     ("≥0", (0, None)), ("≥1", (1, None)), ("≥2", (2, None))],
)  # fmt: skip
def test_count_range_reads_every_form(anzahl: str, expected: tuple[int, int | None]) -> None:
    assert count_range(anzahl) == expected


def test_every_count_of_the_codeliste_is_read() -> None:
    for structure in STRUCTURES.values():
        for obj in structure.objects:
            low, high = count_range(obj.anzahl)
            assert high is None or low <= high, (structure.code, obj)


def test_count_range_refuses_an_unknown_form() -> None:
    with pytest.raises(ValueError):
        count_range("viele")


def codes_fitting(meters: list[tuple[int, str]], **flags: bool) -> set[str]:
    return {code for code, s in STRUCTURES.items() if fits(meters, s, **flags)}


def test_one_consumption_meter_fits_only_the_standard_structure() -> None:
    assert codes_fitting([(1, "Verbrauch")]) == {"9992000000026"}


def test_a_generation_meter_behind_the_grid_meter() -> None:
    found = codes_fitting([(1, BOTH), (2, "Erzeugung")], generation=True)
    assert "9992000000133" in found
    assert not found & {"9992000000026", "9992000000018", "9992000000167"}, found


def test_generation_needs_an_object_for_it() -> None:
    """A consumption meter with a generator on it fits no consumption-only structure."""
    assert codes_fitting([(1, "Verbrauch")], generation=True) == set()


def test_storage_needs_a_storage_object() -> None:
    assert "9992000000109" not in codes_fitting([(1, "Verbrauch")] * 2, storage=True)
    assert "9992000000109" in codes_fitting([(1, "Verbrauch")] * 2)


def test_a_count_over_the_maximum_does_not_fit() -> None:
    assert not fits([(1, BOTH), (1, BOTH)], STRUCTURES["9992000000133"], generation=True)


def test_a_meter_behind_the_grid_meter_needs_a_melo_there() -> None:
    """`...034` has only the MeLo at the grid connection."""
    assert not fits([(1, BOTH), (2, "Erzeugung")], STRUCTURES["9992000000034"], generation=True)


def test_a_cascade_meter_two_levels_down_is_still_behind_the_grid_meter() -> None:
    """Berlin 4.2 (the verified truth sheet): Z2b hangs below the Differenzmessung Z3, yet the
    Codeliste puts every MeLo of `...167` behind the grid connection at Ebene 2."""
    meters = [(1, BOTH), (2, "Erzeugung"), (2, "Erzeugung"), (3, "Erzeugung")]
    assert fits(meters, STRUCTURES["9992000000167"], generation=True, storage=True)


def test_no_meters_fit_only_a_structure_without_a_melo() -> None:
    assert codes_fitting([]) == {"9992000000018"}
