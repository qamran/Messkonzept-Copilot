"""MKC-48 mutation pass (test agent): the wiring and the shared files, gaps the surviving
mutants showed (ids in `handoff/lane-c.md`, "Mutation pass (MKC-48)")."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from mkc.decision.client import DecisionClient
from mkc.decision.thresholds import DEFAULT_BANDS, Band
from tests.decision.fakes import ScriptedDecisionModel, choice, noul

PINNED = "m-pinned"
SEGMENTS = ("household", "commercial", "medium_voltage", "off_topic")


def _pin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bands: dict[str, Any]) -> None:
    path = tmp_path / "bands.yaml"
    path.write_text(yaml.safe_dump({"models": {PINNED: bands}}), encoding="utf-8")
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))


def _advisor(model: str, *, injection: float, label: str, confidence: float) -> Any:
    from mkc.advisor.facts import extract_facts
    from mkc.decision.wiring import INJECTION_QID, SCOPE_QID
    from tests.advisor.fakes import facts_client, household

    def answer(_state: Any, qid: str, _question: Any) -> dict[str, Any]:
        if qid == SCOPE_QID:
            return choice(label, {s: 0.25 for s in SEGMENTS}, confidence)
        if qid == INJECTION_QID:
            return noul(injection)
        return noul(0.995)

    client, _ = facts_client(household())
    scripted = ScriptedDecisionModel(answer=answer, model=model)
    return extract_facts(
        "EFH, 10 kWp PV", "stromnetz-berlin", client, decisions=DecisionClient(scripted)
    )


def test_the_advisor_reads_the_pinned_injection_band(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """f2: 0.2 is unsure for the shipped injection band (0.1, 0.9), so the input is flagged;
    the band pinned for the answering model (0.3, 0.95) reads it as clean."""
    _pin(tmp_path, monkeypatch, {"injection": {"low": 0.3, "high": 0.95}})
    shipped = _advisor("not-pinned", injection=0.2, label="household", confidence=0.995)
    tuned = _advisor(PINNED, injection=0.2, label="household", confidence=0.995)
    assert shipped.flagged
    assert tuned.flagged == []


def test_the_advisor_reads_the_pinned_scope_band(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """f3: "commercial" at confidence 0.6 is unsure for the shipped scope band (0.3, 0.7),
    so the site stays in scope; the pinned band (0.2, 0.5) reads it as a confident label."""
    _pin(tmp_path, monkeypatch, {"scope": {"low": 0.2, "high": 0.5}})
    shipped = _advisor("not-pinned", injection=0.005, label="commercial", confidence=0.6)
    tuned = _advisor(PINNED, injection=0.005, label="commercial", confidence=0.6)
    assert shipped.out_of_scope == []
    assert [note.reason for note in tuned.out_of_scope] == ["commercial"]


def test_pin_bands_creates_the_folder_it_writes_into(tmp_path: Path) -> None:
    """th12: the image's or a test's bands file may sit in a folder that does not exist."""
    from mkc.decision.thresholds import load_bands, pin_bands

    path = tmp_path / "new" / "data" / "decision_bands.yaml"
    pin_bands(PINNED, {"triage": Band(low=0.3, high=0.6)}, path)
    assert load_bands(PINNED, path)["triage"] == Band(low=0.3, high=0.6)
    assert load_bands(PINNED, path)["stated"] == DEFAULT_BANDS["stated"]


def test_a_key_recorded_before_mkc_48_is_unchanged() -> None:
    """mo1 (review N4, decision 126): a call without a structured-output method keeps the key
    it had before MKC-48, so every recorded reply still replays. The literal is the key that
    `replay_key` gave at `d2ad23c` (before the change) for these inputs."""
    from mkc.models.replay import replay_key
    from tests.models.test_client import USER

    key = replay_key(
        role="facts",
        model_id="openrouter:a/cheap",
        method="chat",
        messages=USER,
        tools=[],
        schema=None,
    )
    assert key == "4dc9a7a0d10e78a00ac6462425f25ce22bb15e057680dd70478b838909590a37"
