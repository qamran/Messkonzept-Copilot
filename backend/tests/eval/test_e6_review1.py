"""MKC-34 (E6), review round 1 of PR #522 (rulings A17 to A19; development agent's tests).

- A17: an extraction run that the harness stopped (a run limit, `model_unavailable`) marks
  the candidate `run_stopped`: no accuracy, in `not_run`, the note gives the stop reason.
- A18: a call that raises without usage (the provider may have billed it) is charged its
  projected bound, in the cap's spend and in `spend_eur`.
- A19: a call still in flight (the harness abandoned it at the turn deadline and retries)
  holds its bound until it returns, so a second call cannot pass the cap meanwhile.
"""

import contextlib
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatResult

from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.types import Message, ModelError
from tests.eval.bench import concept, key, module
from tests.eval.e6_fixtures import (
    GOOD,
    Fleet,
    base_config,
    candidates_yaml,
    fake_extract,
    gold,
    write_candidates,
)
from tests.models.fakes import FakeChatModel, ai

READER = "openrouter:x/review"
IN_PRICE = 100.0  # USD per million input tokens (1 EUR = 1 USD)


def payloads(n: int) -> dict[str, dict[str, Any]]:
    numbers = ["5.1", "7.1", "6.1"][:n]
    return {key(x): concept(x) for x in numbers}


def candidates(path: Path, keys: Sequence[str]) -> Any:
    provider, model = READER.split(":", 1)
    entry = {"provider": provider, "model": model, "price": {"input": IN_PRICE, "output": 0}}
    data = {"split": "dev", "keys": list(keys), "roles": {"extract_vision": [entry]}}
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return module("e6").load_candidates(path)


def sent(k: str) -> list[Message]:
    return [Message(role="user", content=f"read {k}")]


def bound(k: str) -> float:
    """The guard's bound of one call: its request's bytes at the input price."""
    return float(module("e6")._size(sent(k))) * IN_PRICE / 1_000_000


def run(tmp_path: Path, model: Any, gold_: dict[str, Any], cap: float | None, extract: Any) -> Any:
    e6 = module("e6")

    def make_client(config: ModelsConfig, tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(config, lambda p, m, t: model, tracers=tracers)

    return e6.run_e6(
        gold_, candidates(tmp_path / "c.yaml", list(gold_)), config=base_config(),
        make_client=make_client, extract=extract, max_eur=cap,
    )  # fmt: skip


# --- A17 ------------------------------------------------------------------------------------


def test_a_stopped_extraction_run_marks_the_candidate_run_stopped(tmp_path: Path) -> None:
    """The arm reports that its run stopped (`e6.RunStopped`, as `harness_extract` raises it
    after reading the run): no accuracy, the key in `not_run`, the reason in the note."""
    e6 = module("e6")
    payloads_ = gold()

    def stopped(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        fake_extract(payloads_)(client, keys[:1])
        raise e6.RunStopped("run_step_limit")

    text = candidates_yaml(roles={"extract_vision": [GOOD]})
    report = e6.run_e6(
        payloads_, e6.load_candidates(write_candidates(tmp_path / "c.yaml", text)),
        config=base_config(), make_client=Fleet().make_client(), extract=stopped,
    )  # fmt: skip
    (row,) = report["cases"]
    assert row["status"] == "run_stopped"
    assert row["accuracy"] is None
    assert report["not_run"] == [row["key"]]
    (note,) = [n for n in report["notes"] if row["key"] in n]
    assert "run_step_limit" in note


# --- A18 ------------------------------------------------------------------------------------


def test_a_call_that_fails_without_usage_is_charged_its_bound(tmp_path: Path) -> None:
    """Each reply has no token usage (`ModelError` after the provider answered). With a cap of
    2.5 bounds, two failed calls are charged and the third is not made."""
    gold_ = payloads(3)
    model = FakeChatModel(responses=[ai("x", usage=False)])

    def per_key(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        for k in keys:
            with contextlib.suppress(ModelError, module("e6").CapReached):
                client.chat("extract_vision", sent(k))
        return {}

    one = bound(next(iter(gold_)))
    report = run(tmp_path, model, gold_, 2.5 * one, per_key)
    assert len(model.seen) == 2
    assert float(report["spend_eur"]) == pytest.approx(2 * one, abs=1e-6)
    assert float(report["spend_eur"]) <= 2.5 * one + 1e-12
    (row,) = report["cases"]
    assert float(row["cost_eur"]) == pytest.approx(2 * one, abs=1e-6)


def test_without_a_cap_a_failed_call_is_still_charged(tmp_path: Path) -> None:
    gold_ = payloads(1)
    model = FakeChatModel(responses=[ai("x", usage=False)])

    def once(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        with contextlib.suppress(ModelError):
            client.chat("extract_vision", sent(keys[0]))
        return {}

    report = run(tmp_path, model, gold_, None, once)
    assert float(report["spend_eur"]) == pytest.approx(bound(next(iter(gold_))), abs=1e-6)


# --- A19 ------------------------------------------------------------------------------------


class Blocking(FakeChatModel):
    """The first call waits until released; later calls answer at once."""

    started: Any = None
    release: Any = None
    waited: bool = False

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        if not self.waited:
            self.waited = True
            self.started.set()
            self.release.wait(10)
        return super()._generate(messages, *args, **kwargs)


def test_a_call_in_flight_holds_its_bound_until_it_returns(tmp_path: Path) -> None:
    """Call 1 is still running (as after the turn deadline); call 2, made meanwhile under a
    cap of 1.5 bounds, would pass it with call 1's bound held: it is refused."""
    gold_ = payloads(2)
    model = Blocking(responses=[ai("x", input_tokens=0, output_tokens=0)])
    model.started, model.release = threading.Event(), threading.Event()
    seen: list[str] = []

    def overlapping(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        first = threading.Thread(target=lambda: client.chat("extract_vision", sent(keys[0])))
        first.start()
        assert model.started.wait(10)
        try:
            client.chat("extract_vision", sent(keys[1]))
            seen.append("made")
        except module("e6").CapReached:
            seen.append("refused")
        finally:
            model.release.set()
            first.join(10)
        return {}

    one = bound(next(iter(gold_)))
    report = run(tmp_path, model, gold_, 1.5 * one, overlapping)
    assert seen == ["refused"]
    assert report["cases"][0]["status"] == "max_eur"


def test_a_returned_call_releases_its_hold(tmp_path: Path) -> None:
    """After call 1 returned (0 tokens, cost 0), its bound is no longer held: call 2 fits."""
    gold_ = payloads(2)
    model = FakeChatModel(responses=[ai("x", input_tokens=0, output_tokens=0)])

    def serial(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        for k in keys:
            client.chat("extract_vision", sent(k))
        return {}

    one = bound(next(iter(gold_)))
    report = run(tmp_path, model, gold_, 1.5 * one, serial)
    assert len(model.seen) == 2
    assert report["not_run"] == []
