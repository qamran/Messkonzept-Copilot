"""MKC-48 (feature 68): tuned bands are pinned in config, per model id (design section 6,
decision 68 (3), ADR 004), and the wiring reads them.

`DEFAULT_BANDS` stays as shipped (MKC-47's `test_the_default_bands_leave_a_coin_flip_unsure`
holds it): tuned values go into a bands file, keyed by the model id that answered
(`Decisions.model_id`), and fall back to `DEFAULT_BANDS` for an id or a band not pinned.

Pinned interface, `mkc.decision.thresholds`:

- `BANDS_FILE`: the committed file, `backend/data/decision_bands.yaml`;
  `Settings.decision_bands_file` (`MKC_DECISION_BANDS_FILE`, empty = `BANDS_FILE`) points
  elsewhere, like `gold_split_file` (the image's copy, a test's temp file).
- File format: `models: {<model id>: {<band name>: {low: <float>, high: <float>}}}`.
- `load_bands(model_id, path=None) -> Mapping[str, Band]`: the pinned bands of `model_id`
  over `DEFAULT_BANDS`; `path=None` reads the settings' file. A missing file or an unknown id
  gives the defaults; a band that is not valid raises `ValueError`.
- `pin_bands(model_id, bands, path) -> None`: writes the bands of one model id and keeps the
  other ids' bands.
- The wiring (`triage_pages`, `guard_text`, the advisor's `apply_decisions`) reads the bands of
  the model id that answered.

The real numbers wait for the final eval, so no test asks for a committed model id.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

from mkc.decision.client import DecisionClient
from mkc.decision.thresholds import DEFAULT_BANDS, Band
from tests.decision.fakes import ScriptedDecisionModel, choice, noul

ROOT = Path(__file__).resolve().parents[3]
PINNED = "m-pinned"


def _thresholds() -> Any:
    import mkc.decision.thresholds as thresholds

    return thresholds


def _file(tmp_path: Path, bands: dict[str, dict[str, float]], model: str = PINNED) -> Path:
    path = tmp_path / "bands.yaml"
    path.write_text(yaml.safe_dump({"models": {model: bands}}), encoding="utf-8")
    return path


# --- the file ------------------------------------------------------------------------------


def test_pinned_bands_round_trip_over_the_defaults(tmp_path: Path) -> None:
    t = _thresholds()
    path = tmp_path / "bands.yaml"
    t.pin_bands(PINNED, {"triage": Band(low=0.3, high=0.6)}, path)
    bands = t.load_bands(PINNED, path)
    assert bands["triage"] == Band(low=0.3, high=0.6)
    for name in set(DEFAULT_BANDS) - {"triage"}:
        assert bands[name] == DEFAULT_BANDS[name], name


def test_pinning_one_model_keeps_the_others(tmp_path: Path) -> None:
    t = _thresholds()
    path = tmp_path / "bands.yaml"
    t.pin_bands("model-a", {"stated": Band(low=0.25, high=0.55)}, path)
    t.pin_bands("model-b", {"stated": Band(low=0.4, high=0.7)}, path)
    assert t.load_bands("model-a", path)["stated"] == Band(low=0.25, high=0.55)
    assert t.load_bands("model-b", path)["stated"] == Band(low=0.4, high=0.7)


def test_the_file_format_is_models_then_bands(tmp_path: Path) -> None:
    path = _file(tmp_path, {"injection": {"low": 0.05, "high": 0.5}})
    assert _thresholds().load_bands(PINNED, path)["injection"] == Band(low=0.05, high=0.5)


def test_an_unknown_model_or_a_missing_file_gives_the_defaults(tmp_path: Path) -> None:
    t = _thresholds()
    path = _file(tmp_path, {"triage": {"low": 0.3, "high": 0.6}})
    assert dict(t.load_bands("another-model", path)) == dict(DEFAULT_BANDS)
    assert dict(t.load_bands(PINNED, tmp_path / "missing.yaml")) == dict(DEFAULT_BANDS)


def test_a_band_that_is_not_valid_is_refused(tmp_path: Path) -> None:
    path = _file(tmp_path, {"triage": {"low": 0.8, "high": 0.2}})
    with pytest.raises(ValueError):
        _thresholds().load_bands(PINNED, path)


def test_the_committed_bands_file_exists_and_loads() -> None:
    t = _thresholds()
    assert Path(t.BANDS_FILE).resolve() == (ROOT / "backend" / "data" / "decision_bands.yaml")
    data = yaml.safe_load(Path(t.BANDS_FILE).read_text(encoding="utf-8")) or {}
    for model_id in data.get("models") or {}:
        t.load_bands(model_id, t.BANDS_FILE)  # every pinned band is valid
    assert dict(t.load_bands("no-such-model", t.BANDS_FILE)) == dict(DEFAULT_BANDS)


def test_the_settings_name_the_bands_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.config import Settings

    path = _file(tmp_path, {"triage": {"low": 0.3, "high": 0.6}})
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))
    assert Settings().decision_bands_file == str(path)
    assert _thresholds().load_bands(PINNED)["triage"] == Band(low=0.3, high=0.6)


# --- the wiring reads the pinned bands of the model that answered -------------------------


def _decisions(value: float, model: str) -> tuple[DecisionClient, ScriptedDecisionModel]:
    scripted = ScriptedDecisionModel(answer=lambda _s, _q, _x: noul(value), model=model)
    return DecisionClient(scripted), scripted


def test_triage_reads_the_pinned_band(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """0.55 is unsure for the shipped triage band (0.1, 0.9), so the page is kept; the band
    pinned for the answering model (0.6, 0.7) reads it as no and skips it."""
    from mkc.decision.wiring import triage_pages

    path = _file(tmp_path, {"triage": {"low": 0.6, "high": 0.7}})
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))
    assert triage_pages(_decisions(0.55, PINNED)[0], ["Seite"]) == [False]
    assert triage_pages(_decisions(0.55, "not-pinned")[0], ["Seite"]) == [True]


def test_the_injection_guard_reads_the_pinned_band(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """0.2 is unsure for the shipped injection band (0.1, 0.9), so the text is flagged; the
    pinned band (0.3, 0.95) reads it as clean."""
    from mkc.decision.wiring import guard_text

    path = _file(tmp_path, {"injection": {"low": 0.3, "high": 0.95}})
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))
    assert guard_text(_decisions(0.2, PINNED)[0], "Text", "retrieved") is None
    assert guard_text(_decisions(0.2, "not-pinned")[0], "Text", "retrieved") is not None


def _advisor(stated: float, model: str) -> Any:
    from mkc.advisor.facts import extract_facts
    from mkc.decision.wiring import INJECTION_QID, SCOPE_QID
    from tests.advisor.fakes import facts_client, household

    segments = ("household", "commercial", "medium_voltage", "off_topic")

    def answer(_state: Any, qid: str, _question: Any) -> dict[str, Any]:
        if qid == SCOPE_QID:
            return choice(
                "household", {s: 0.995 if s == "household" else 0.0 for s in segments}, 0.995
            )
        if qid == INJECTION_QID:
            return noul(0.005)
        return noul(stated)

    client, _ = facts_client(household())
    scripted = ScriptedDecisionModel(answer=answer, model=model)
    return extract_facts(
        "EFH, 10 kWp PV", "stromnetz-berlin", client, decisions=DecisionClient(scripted)
    )


def test_the_advisor_reads_the_pinned_stated_band(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """N5: "stated" at 0.65 is unsure for the shipped band (0.2, 0.8), so every fact is nulled
    and asked; with the band pinned for the answering model (0.3, 0.6) the facts are kept."""
    path = _file(tmp_path, {"stated": {"low": 0.3, "high": 0.6}})
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))
    shipped = _advisor(0.65, "not-pinned")
    assert "pv.kwp" in shipped.unknown
    tuned = _advisor(0.65, PINNED)
    assert "pv.kwp" not in tuned.unknown
    assert tuned.pv is not None and tuned.pv.kwp is not None
