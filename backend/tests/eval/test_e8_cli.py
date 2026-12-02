"""MKC-48 (coordinator rulings 2 and 3, development agent): the spend meters and `mkc eval e8`.

- `TraceMeter` sums the EUR cost of the `llm` backend's model calls (`CallTrace.usage`).
- `UsdMeter` reads OpenRouter's `usage.cost` (USD) from each `jev` response on the HTTP
  client it builds (`ClassifierResponse.usage` drops the field) and converts it with the rate
  of `models.yaml`; a response without a cost leaves the spend unknown (None), never 0.
- `mkc eval e8` runs the committed sets through the `llm` backend on replay, writes the
  report, and with `--pin` pins the bands tuned on dev for the model that answered. `jev` has
  no replay: outside `MKC_MODEL_MODE=live` the command refuses it before building anything.
"""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx2
import pytest
import yaml
from langchain_core.decisions import Noul
from pydantic import SecretStr
from typer.testing import CliRunner

from mkc.cli import app
from mkc.config import Settings
from mkc.models.client import CallTrace, ModelClient
from mkc.models.replay import ReplayStore
from mkc.models.types import Usage
from tests.decision.llm_fakes import EchoStructuredChatModel
from tests.models.fakes import ai, fake
from tests.models.test_client import Built, config

runner = CliRunner()


def _trace(cost: float | None) -> CallTrace:
    usage = None if cost is None else Usage(input_tokens=1, output_tokens=1, cost_eur=cost)
    return CallTrace("decide", "chat_structured", "replay", "openrouter:a/cheap", 0, usage, None)


def test_the_trace_meter_sums_the_eur_cost_of_the_calls() -> None:
    from mkc.eval.e8 import TraceMeter

    meter = TraceMeter()
    assert meter.spend() == Decimal(0)
    for cost in (0.001, 0.0025, None):  # a failed call has no usage
        meter(_trace(cost))
    assert meter.spend() == Decimal("0.0035")


def _jev(meter: Any, body: dict[str, Any]) -> Any:
    from mkc.models.providers import build_decision_model

    def handler(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=body)

    client = meter.http_client(timeout=5.0, transport=httpx2.MockTransport(handler))
    settings = Settings(openrouter_api_key=SecretStr("or-key"))
    return build_decision_model(settings, http_client=client)


BODY = {
    "model": "typesafe/jev-1.14-20261014",
    "answers": {"q": {"type": "noul", "noul": 0.98}},
    "usage": {"input_tokens": 283, "output_tokens": 22, "cost": 0.00002},
}


def test_the_usd_meter_reads_openrouters_cost_and_converts_it() -> None:
    from mkc.eval.e8 import UsdMeter

    meter = UsdMeter(eur_per_usd=0.9)
    model = _jev(meter, BODY)
    for _ in range(2):
        model.invoke({"state": "Synthetic site.", "questions": {"q": Noul(instructions="PV?")}})
    assert meter.usd() == Decimal("0.00004")
    assert meter.spend() == Decimal("0.000036")


def test_a_response_without_a_cost_leaves_the_spend_unknown() -> None:
    from mkc.eval.e8 import UsdMeter

    meter = UsdMeter(eur_per_usd=0.9)
    body = {**BODY, "usage": {"input_tokens": 283, "output_tokens": 22}}
    _jev(meter, body).invoke(
        {"state": "Synthetic site.", "questions": {"q": Noul(instructions="PV?")}}
    )
    assert meter.spend() is None


# --- the command ----------------------------------------------------------------------------


@pytest.fixture
def clients(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    """`make_client` gives a recorder over the echo model first, then a replayer whose
    factory must never be called."""
    store = ReplayStore(tmp_path / "replay")
    state: dict[str, Any] = {"mode": "record", "replay_factory": Built(fake())}

    def make_client(_settings: Settings, tracers: Any) -> ModelClient:
        if state["mode"] == "record":
            echo = EchoStructuredChatModel(responses=[ai("unused")], number=0.9)
            return ModelClient(config(), Built(echo), mode="record", store=store, tracers=tracers)
        factory = state["replay_factory"]
        return ModelClient(config(), factory, mode="replay", store=store, tracers=tracers)

    monkeypatch.setattr("mkc.cli.make_client", make_client)
    monkeypatch.setenv("MKC_MODEL_MODE", "replay")
    return state


def _report(out: Path) -> dict[str, Any]:
    (path,) = out.glob("*-e8.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_command_runs_the_committed_sets_on_replay(
    clients: dict[str, Any], tmp_path: Path
) -> None:
    recorded = runner.invoke(app, ["eval", "e8", "--split", "dev", "--out", str(tmp_path / "a")])
    assert recorded.exit_code == 0, recorded.output
    clients["mode"] = "replay"
    replayed = runner.invoke(app, ["eval", "e8", "--split", "dev", "--out", str(tmp_path / "b")])
    assert replayed.exit_code == 0, replayed.output
    assert clients["replay_factory"].calls == []
    first, second = _report(tmp_path / "a"), _report(tmp_path / "b")
    assert second["suite"] == "e8" and second["split"] == "dev"
    assert set(second["set_sizes"]) == {"scope", "stated", "injection", "triage"}
    assert set(second["metrics"]["stated"]) == {"llm"}
    assert [c["passed"] for c in second["cases"]] == [c["passed"] for c in first["cases"]]
    assert second["eur_per_usd"] is not None
    assert "score" in second["not_measured"]
    assert "e8" in replayed.output


def test_pin_writes_the_bands_tuned_on_dev_for_the_answering_model(
    clients: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bands = tmp_path / "bands.yaml"
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(bands))
    result = runner.invoke(
        app, ["eval", "e8", "--split", "dev", "--pin", "--out", str(tmp_path / "r")]
    )
    assert result.exit_code == 0, result.output
    pinned = yaml.safe_load(bands.read_text(encoding="utf-8"))["models"]
    assert set(pinned) == {"openrouter:a/cheap"}
    assert set(pinned["openrouter:a/cheap"]) == {"scope", "stated", "injection", "triage"}


def test_pin_on_the_test_split_is_refused(clients: dict[str, Any], tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["eval", "e8", "--split", "test", "--pin", "--out", str(tmp_path / "r")]
    )
    assert result.exit_code == 2
    assert "dev" in result.output
    assert not (tmp_path / "r").exists()


def test_jev_is_refused_outside_live_mode(
    clients: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def built(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("no decision model may be built outside live mode")

    monkeypatch.setattr("mkc.models.providers.build_decision_model", built)
    result = runner.invoke(app, ["eval", "e8", "--backend", "jev", "--out", str(tmp_path / "r")])
    assert result.exit_code == 2
    assert "live" in result.output
