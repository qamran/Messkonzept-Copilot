"""MKC-365.2 (ruling B3, decision 326): `mkc eval e3 --facts-from-text`.

With the option, the advisor of each scenario is production's: `extract_facts(scenario.text,
operator, client, decisions=DecisionClient.from_settings(settings))`, then `recommend` on the
extracted facts. The facts client is `make_client(settings, ...)` (traced, so the report's
`models` and `spend_eur` count the facts calls). The report has the same shape, plus one note:
"facts: extracted from the scenario text by the `facts` role".

- A scenario without a `text` exits 2 with `sets:`, before the database (the set check).
- A failed extraction is a failed case (its `error` set), not retried; the run goes on.
- Without the option nothing changes: no facts call and no note.

Here the facts client is a real `ModelClient` over a scripted fake model, and
`DecisionClient.from_settings` is replaced in every test, so no provider is ever reached.
"""

from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import HumanMessage
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.config import Settings
from mkc.models.client import ModelClient
from mkc.models.types import ModelError
from tests.advisor.fakes import SCHEMA_NAME, household
from tests.advisor.scenarios import OPERATOR
from tests.eval.test_e3_cli import _report, replay, sessions, stored, write_sets
from tests.eval.test_e3_runner import DEV_SCENARIO, TEST_SCENARIOS
from tests.models.fakes import FakeChatModel, ai, fake
from tests.models.test_client import Built, config

__all__ = ["replay", "sessions", "stored"]

RUNNER = CliRunner()
NOTE = "facts: extracted from the scenario text by the `facts` role"
T1_FACTS = household(
    pv={"kwp": 9.5, "feed_in": "surplus", "generation_metered": True, "plug_in": False},
    battery=None,
    sve=[],
    extra_households=None,
)
"""What every scripted facts call answers: t1's site, so every case advises on t1's facts."""


class Decisions:
    """The decision client `from_settings` hands out: it records and fails, so the facts
    degrade to `unchecked`, as production does when the decisions are unavailable."""

    def __init__(self) -> None:
        self.states: list[str] = []
        self.built = 0

    def decide(self, state: str, _questions: Any) -> Any:
        self.states.append(state)
        raise ModelError("no decision in this test")


@pytest.fixture
def decisions(monkeypatch: pytest.MonkeyPatch) -> Decisions:
    stub = Decisions()

    def from_settings(_settings: Settings, **_kwargs: Any) -> Decisions:
        stub.built += 1
        return stub

    monkeypatch.setattr("mkc.decision.client.DecisionClient.from_settings", from_settings)
    return stub


def _scripted(monkeypatch: pytest.MonkeyPatch, model: FakeChatModel) -> None:
    def make_client(_settings: Settings, tracers: Any) -> ModelClient:
        return ModelClient(config(), Built(model), mode="live", tracers=tracers)

    monkeypatch.setattr("mkc.cli.make_client", make_client)


def _facts_model(count: int) -> FakeChatModel:
    calls = [{"id": f"facts-{i}", "name": SCHEMA_NAME, "args": T1_FACTS} for i in range(count)]
    return fake(*(ai("", tool_calls=[call]) for call in calls))


def _run(sets: Path, out: Path, *extra: str) -> Any:
    args = ["eval", "e3", "--sets", str(sets), "--out", str(out), "--no-judge", *extra]
    return RUNNER.invoke(app, args)


def test_the_facts_come_from_the_scenario_text(
    stored: sessionmaker[Session],
    decisions: Decisions,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    model = _facts_model(len(TEST_SCENARIOS))
    _scripted(monkeypatch, model)
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = _run(sets, out, "--facts-from-text")

    assert result.exit_code == 0, result.output
    report = _report(out)
    # One facts call per test scenario, each with that scenario's text as data.
    assert len(model.seen) == len(TEST_SCENARIOS)
    sent = [str(m.content) for messages in model.seen for m in messages
            if isinstance(m, HumanMessage)]  # fmt: skip
    for key, scenario in TEST_SCENARIOS.items():
        text = scenario.split("text: ", 1)[1].split("\n", 1)[0]
        assert any(text in s for s in sent), key
    # Every case advised on the extracted facts (t1's site), not on its given facts.
    assert [c["top1"] for c in report["cases"]] == ["3"] * len(TEST_SCENARIOS)
    # Production's decisions: built from the settings, asked about each scenario's text.
    assert decisions.built == 1
    assert len(decisions.states) == len(TEST_SCENARIOS)
    # The same report shape, plus the note; the facts calls are counted.
    assert report["suite"] == "e3" and report["set_sizes"] == {OPERATOR: len(TEST_SCENARIOS)}
    assert NOTE in report["notes"]
    assert report["models"] and report["spend_eur"] is not None


def test_a_failed_extraction_is_a_failed_case(
    stored: sessionmaker[Session],
    decisions: Decisions,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    model = fake(error=RuntimeError("the provider is down"))
    _scripted(monkeypatch, model)
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = _run(sets, out, "--facts-from-text")

    assert result.exit_code == 0, result.output
    report = _report(out)
    assert len(model.seen) == len(TEST_SCENARIOS)  # one call each, no retry
    assert all(not c["passed"] and c["error"] for c in report["cases"])
    assert report["metrics"][OPERATOR]["errors"] == len(TEST_SCENARIOS)
    assert NOTE in report["notes"]


@pytest.mark.parametrize("text", [None, "   "])
def test_a_scenario_without_text_exits_2_before_the_database(
    decisions: Decisions, tmp_path: Path, text: str | None
) -> None:
    """No database fixture: the set check comes first."""
    line = "" if text is None else f"    text: '{text}'\n"
    bare = TEST_SCENARIOS["t1"].replace(TEST_SCENARIOS["t1"].splitlines()[2] + "\n", line)
    assert "text:" not in bare or text is not None
    sets = write_sets(tmp_path / "sets", DEV_SCENARIO + bare)

    result = _run(sets, tmp_path / "out", "--facts-from-text")

    assert result.exit_code == 2, result.output
    assert "sets:" in result.output
    assert "text" in result.output
    assert not (tmp_path / "out").exists()


def test_a_client_that_cannot_be_built_exits_2_with_no_report(
    stored: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Unlike the api (which degrades to `unchecked`), the eval stops: a report on facts
    without their decisions would not measure production's extraction."""
    _scripted(monkeypatch, _facts_model(1))

    def from_settings(_settings: Settings, **_kwargs: Any) -> Any:
        raise ModelError("no decision backend")

    monkeypatch.setattr("mkc.decision.client.DecisionClient.from_settings", from_settings)
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = _run(sets, out, "--facts-from-text")

    assert result.exit_code == 2, result.output
    assert "facts:" in result.output
    assert not out.exists()


def test_without_the_option_nothing_changes(
    stored: sessionmaker[Session], replay: Built, decisions: Decisions, tmp_path: Path
) -> None:
    sets = write_sets(tmp_path / "sets")
    out = tmp_path / "out"

    result = _run(sets, out)

    assert result.exit_code == 0, result.output
    report = _report(out)
    assert replay.calls == []
    assert decisions.built == 0
    assert NOTE not in report["notes"]
    assert report["spend_eur"] is None
