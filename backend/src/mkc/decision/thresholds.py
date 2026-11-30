"""Thresholds as bands (MKC-47, design section 6, ADR 004).

A decision's probability is read against a band, not one cut-off: at or above `high` is
"yes", at or below `low` is "no", anything between is "unsure". The wiring treats "unsure"
fail-safe (decision 97): it keeps the extraction's scope, asks the follow-up question, flags
the text and keeps the page.

`DEFAULT_BANDS` holds the shipped defaults, one band per wired decision. They are wide on
purpose: a coin flip is never confident. MKC-48 (E8) tunes them on the dev split and pins
them per model id. For a Choice (the scope guard), the band is compared with the answer's
`confidence`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

Verdict = Literal["yes", "no", "unsure"]


@dataclass(frozen=True)
class Band:
    low: float
    high: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.low <= self.high <= 1.0:
            raise ValueError(f"a band needs 0 <= low <= high <= 1, got {self.low}, {self.high}")

    def verdict(self, probability: float) -> Verdict:
        """Yes at or above `high`, no at or below `low`, unsure between."""
        if probability >= self.high:
            return "yes"
        if probability <= self.low:
            return "no"
        return "unsure"


DEFAULT_BANDS: Mapping[str, Band] = MappingProxyType(
    {
        # Scope guard (a Choice; compared with its confidence): only a confident label
        # overrides the extraction's scope.
        "scope": Band(low=0.3, high=0.7),
        # "Is it stated?" per fact: only a confident yes keeps the extracted value.
        "stated": Band(low=0.2, high=0.8),
        # Injection guard: anything not confidently clean is flagged.
        "injection": Band(low=0.1, high=0.9),
        # Page triage: only a confident no skips a page.
        "triage": Band(low=0.1, high=0.9),
    }
)
