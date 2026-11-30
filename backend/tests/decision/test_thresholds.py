"""MKC-47: thresholds are bands, not single cut-offs (design section 6, ruling 3).

`mkc.decision.thresholds.Band(low, high)`: a probability at or above `high` is "yes", at or
below `low` is "no", anything between is "unsure". The shipped defaults live in
`DEFAULT_BANDS`, one band per wired decision; MKC-48 tunes them on the dev split.
"""

import importlib
from types import ModuleType

import pytest

WIRED = {"scope", "stated", "injection", "triage"}
"""The band names the wiring uses (assumption 4)."""


def _thresholds() -> ModuleType:
    return importlib.import_module("mkc.decision.thresholds")


def test_thresholds_compared_as_bands() -> None:
    band = _thresholds().Band(low=0.2, high=0.8)
    assert [band.verdict(p) for p in (0.0, 0.05, 0.2)] == ["no", "no", "no"]
    assert [band.verdict(p) for p in (0.21, 0.5, 0.79)] == ["unsure"] * 3
    assert [band.verdict(p) for p in (0.8, 0.95, 1.0)] == ["yes", "yes", "yes"]


@pytest.mark.parametrize(("low", "high"), [(0.8, 0.2), (-0.1, 0.5), (0.5, 1.1)])
def test_a_band_must_be_ordered_and_inside_zero_to_one(low: float, high: float) -> None:
    with pytest.raises(ValueError):
        _thresholds().Band(low=low, high=high)


def test_every_wired_decision_has_a_default_band() -> None:
    bands = _thresholds().DEFAULT_BANDS
    assert set(bands) >= WIRED


def test_the_default_bands_leave_a_coin_flip_unsure() -> None:
    """0.5 is never a confident answer; the wiring tests answer 0.005 and 0.995, which every
    default band must read as "no" and "yes"."""
    for name, band in _thresholds().DEFAULT_BANDS.items():
        assert band.verdict(0.5) == "unsure", name
        assert band.verdict(0.005) == "no", name
        assert band.verdict(0.995) == "yes", name
