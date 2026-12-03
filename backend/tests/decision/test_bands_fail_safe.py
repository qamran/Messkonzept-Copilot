"""MKC-48, review round 1 note N1: a bands file that cannot be read never breaks a request.

`load_bands` refuses a band that is not valid (`ValueError`), as it should for `mkc eval e8`.
The wiring and the advisor read the bands through `bands_for(model_id)` instead: a file that
is not valid (a bad hand edit, broken YAML, a wrong shape) gives the shipped `DEFAULT_BANDS`,
which are fail-safe by design (decision 125), and logs a warning naming the file. A request
never fails on it (no 500 from `/api/advisor/facts`).

`bands_for` reads the file once per version of it (path, modification time, size), not once
per decision.
"""

import logging
import os
from pathlib import Path

import pytest

from mkc.decision.client import DecisionClient
from mkc.decision.thresholds import DEFAULT_BANDS
from tests.decision.fakes import ScriptedDecisionModel, noul
from tests.decision.test_pinned_bands import PINNED, _advisor

BROKEN = {
    "invalid band": "models:\n  m-pinned:\n    triage: {low: 0.8, high: 0.2}\n",
    "broken yaml": "models: {m-pinned: [unclosed\n",
    "wrong shape": "- just\n- a list\n",
}


@pytest.fixture(params=sorted(BROKEN))
def broken(request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "bands.yaml"
    path.write_text(BROKEN[request.param], encoding="utf-8")
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))
    return path


def test_load_bands_still_refuses_a_broken_file(broken: Path) -> None:
    from mkc.decision.thresholds import load_bands

    with pytest.raises(ValueError):
        load_bands(PINNED, broken)


def test_bands_for_falls_back_to_the_defaults_and_logs(
    broken: Path, caplog: pytest.LogCaptureFixture
) -> None:
    from mkc.decision.thresholds import bands_for

    with caplog.at_level(logging.WARNING):
        assert dict(bands_for(PINNED)) == dict(DEFAULT_BANDS)
    assert str(broken) in caplog.text


def _client(value: float) -> DecisionClient:
    return DecisionClient(ScriptedDecisionModel(answer=lambda *_: noul(value), model=PINNED))


def test_the_guards_degrade_to_the_defaults(broken: Path) -> None:
    from mkc.decision.wiring import guard_text, triage_pages

    assert guard_text(_client(0.2), "Text", "retrieved") is not None  # default: flagged
    assert triage_pages(_client(0.55), ["Seite"]) == [True]  # default: kept


def test_the_advisor_degrades_to_the_defaults(broken: Path) -> None:
    facts = _advisor(0.65, PINNED)  # no exception; the shipped stated band asks the fact
    assert "pv.kwp" in facts.unknown


def test_the_file_is_read_once_per_version(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import mkc.decision.thresholds as thresholds

    path = tmp_path / "bands.yaml"
    path.write_text("models:\n  m-pinned:\n    triage: {low: 0.3, high: 0.6}\n", "utf-8")
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))
    reads: list[Path] = []
    real = thresholds._read

    def counted(p: Path) -> dict:  # type: ignore[type-arg]
        reads.append(p)
        return real(p)

    monkeypatch.setattr(thresholds, "_read", counted)
    for _ in range(3):
        assert thresholds.bands_for(PINNED)["triage"].low == 0.3
    assert len(reads) == 1
    path.write_text("models:\n  m-pinned:\n    triage: {low: 0.25, high: 0.6}\n", "utf-8")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000))
    assert thresholds.bands_for(PINNED)["triage"].low == 0.25
    assert len(reads) == 2
