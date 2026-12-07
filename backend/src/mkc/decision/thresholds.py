"""Thresholds as bands (MKC-47, design section 6, ADR 004).

A decision's probability is read against a band, not one cut-off: at or above `high` is
"yes", at or below `low` is "no", anything between is "unsure". The wiring treats "unsure"
fail-safe (decision 97): it keeps the extraction's scope, asks the follow-up question, flags
the text and keeps the page.

`DEFAULT_BANDS` holds the shipped defaults, one band per wired decision. They are wide on
purpose: a coin flip is never confident. MKC-48 (E8) tunes them on the dev split and pins
them per model id in `BANDS_FILE` (`load_bands`, `pin_bands`); the wiring reads the bands of
the model that answered (`bands_for`), and a model or band not pinned keeps its default. For
a Choice (the scope guard), the band is compared with the answer's `confidence`.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

import yaml

Verdict = Literal["yes", "no", "unsure"]

log = logging.getLogger("mkc.decision")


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


# --- MKC-48: bands pinned per model id ----------------------------------------------------

BANDS_FILE = Path(__file__).resolve().parents[3] / "data" / "decision_bands.yaml"
"""The committed bands file. `MKC_DECISION_BANDS_FILE` names another (the image's copy)."""

_HEADER = (
    "# Decision bands pinned per model id (MKC-48, decision 125). Written by\n"
    "# `mkc eval e8 --pin` from the dev split; a model id or band not listed keeps\n"
    "# `DEFAULT_BANDS`. Format: models: {<model id>: {<band name>: {low: .., high: ..}}}\n"
)


def bands_path() -> Path:
    """`MKC_DECISION_BANDS_FILE`, else `BANDS_FILE`, else the image's: the one reader of the
    setting, also for `mkc eval e8 --pin` (MKC-537, decision 267)."""
    from mkc.config import Settings, data_path  # read at call time: a changed setting applies

    return data_path(Settings().decision_bands_file, BANDS_FILE, "MKC_DECISION_BANDS_FILE")


def _bands_path(path: Path | None) -> Path:
    return bands_path() if path is None else path


def _read(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: not valid YAML ({type(error).__name__})") from error
    if data is None:
        return {}
    if not isinstance(data, dict) or not isinstance(data.get("models") or {}, dict):
        raise ValueError(f"{path}: expected `models: {{<model id>: {{<band>: ...}}}}`")
    return data


def _band(name: str, value: Any) -> Band:
    if not isinstance(value, dict) or set(value) != {"low", "high"}:
        raise ValueError(f"band {name!r}: expected {{low: ..., high: ...}}, got {value!r}")
    return Band(low=float(value["low"]), high=float(value["high"]))


def load_bands(model_id: str, path: Path | None = None) -> Mapping[str, Band]:
    """The bands of `model_id`: its pinned bands over `DEFAULT_BANDS`. `path=None` reads the
    file the settings name. A missing file or an unknown id gives the defaults; a band that
    is not valid raises `ValueError`."""
    return _merged(_read(_bands_path(path)), model_id)


def _merged(data: Mapping[str, Any], model_id: str) -> Mapping[str, Band]:
    pinned = (data.get("models") or {}).get(model_id) or {}
    if not isinstance(pinned, dict):
        raise ValueError(f"model {model_id!r}: expected a mapping of bands")
    return MappingProxyType({**DEFAULT_BANDS, **{n: _band(n, v) for n, v in pinned.items()}})


_cache: dict[tuple[str, int, int], dict[str, Any]] = {}


def bands_for(model_id: str) -> Mapping[str, Band]:
    """The bands the wiring and the advisor read (MKC-48, review N1): `load_bands` over the
    settings' file, read once per version of it (path, modification time, size). A file that
    cannot be read or is not valid never fails a request: it gives the shipped
    `DEFAULT_BANDS` (fail-safe by design, decision 125) and logs a warning naming the file."""
    path = _bands_path(None)
    try:
        try:
            stat = path.stat()
        except FileNotFoundError:
            return DEFAULT_BANDS
        key = (str(path), stat.st_mtime_ns, stat.st_size)
        if key not in _cache:
            _cache.clear()
            _cache[key] = _read(path)
        return _merged(_cache[key], model_id)
    except (OSError, ValueError) as error:
        log.warning("decision bands file %s not usable, shipped bands used: %s", path, error)
        return DEFAULT_BANDS


def pin_bands(model_id: str, bands: Mapping[str, Band], path: Path) -> None:
    """Write the bands of `model_id` into `path` and keep the other ids' bands."""
    data = _read(path)
    models = dict(data.get("models") or {})
    models[model_id] = {name: {"low": b.low, "high": b.high} for name, b in bands.items()}
    path.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump({"models": models}, sort_keys=True, allow_unicode=True)
    path.write_text(_HEADER + body, encoding="utf-8")
