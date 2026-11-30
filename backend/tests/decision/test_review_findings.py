"""MKC-47 (ruling 5): MKC-46's open review findings, and the pin of `langchain-typesafe`.

Offline: the real `build_decision_model` over an `httpx2.MockTransport`, as in
`test_provider_requests.py`. The `jev` path goes through `DecisionClient.from_settings`, with
`build_decision_model` replaced by one bound to the mock transport.
"""

import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from langchain_core.decisions import Noul
from pydantic import SecretStr

from mkc.config import Settings
from mkc.models import providers
from mkc.models.types import TransientModelError

Handler = Callable[[httpx2.Request], httpx2.Response]
PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"
SETTINGS = Settings(
    decision_backend="jev", openrouter_api_key=SecretStr("or-key"), turn_timeout_seconds=42
)
USAGE = {"input_tokens": 9, "output_tokens": 3}


def _refused(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("synthetic connection failure", request=request)


def _rate_limited(_request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(429, headers={"retry-after": "7"}, json={"error": "rate limited"})


def _refusal(_request: httpx2.Request) -> httpx2.Response:
    body = {"model": "typesafe/jev-1.14", "answers": {"q": {"type": "refusal"}}, "usage": USAGE}
    return httpx2.Response(200, json=body)


def _model(handler: Handler) -> Any:
    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    return providers.build_decision_model(SETTINGS, http_client=client)


def _raised(handler: Handler) -> Exception:
    with pytest.raises(Exception) as caught:
        _model(handler).invoke(
            {"state": "Synthetic site.", "questions": {"q": Noul(instructions="PV?")}}
        )
    return caught.value


def _jev_client(monkeypatch: pytest.MonkeyPatch, handler: Handler) -> Any:
    from mkc.decision.client import DecisionClient

    model = _model(handler)
    monkeypatch.setattr(providers, "build_decision_model", lambda *_a, **_k: model)
    return DecisionClient.from_settings(SETTINGS)


# --- classify_error gaps (ADR 004, decision 69 (5)) -------------------------------------


def test_a_decision_connection_error_is_transient() -> None:
    mapped = providers.classify_error(_raised(_refused))
    assert isinstance(mapped, TransientModelError)


def test_a_decision_rate_limit_keeps_its_retry_after_in_seconds() -> None:
    mapped = providers.classify_error(_raised(_rate_limited))
    assert isinstance(mapped, TransientModelError)
    assert mapped.retry_after == pytest.approx(7.0)


def test_decide_raises_the_mapped_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """The harness retries a `TransientModelError` (MKC-18); the cause is kept."""
    client = _jev_client(monkeypatch, _refused)
    with pytest.raises(TransientModelError) as caught:
        client.noul("Does the site have a PV system?", "Synthetic site.")
    assert caught.value.__cause__ is not None


# --- refusals ----------------------------------------------------------------------------


def test_a_refusal_is_a_decision_error_not_an_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    """A `{"type": "refusal"}` answer fails the library's validation (MKC-46 finding); the
    caller sees a `DecisionError`, never a guessed answer and never a retry (assumption 11)."""
    from mkc.decision.types import DecisionError

    client = _jev_client(monkeypatch, _refusal)
    with pytest.raises(DecisionError) as caught:
        client.noul("Does the site have a PV system?", "Synthetic site.")
    assert not isinstance(caught.value, TransientModelError)


# --- MKC-46 mutation survivors 7, 8 and 12: guards, green before MKC-47 --------------------


@pytest.mark.parametrize(("yes", "no"), [("A heat pump is named.", ""), ("", "None is named.")])
def test_a_one_sided_noul_criterion_is_sent(yes: str, no: str) -> None:
    from mkc.decision.client import DecisionClient
    from mkc.decision.types import NoulQuestion
    from tests.decision.fakes import FakeDecisionModel, noul, response

    model = FakeDecisionModel(body=response({"q": noul(0.5)}))
    DecisionClient(model).decide(
        "Synthetic site.", {"q": NoulQuestion(instructions="?", yes=yes, no=no)}
    )
    ((_, questions),) = model.seen
    criteria = questions["q"].criteria
    assert criteria is not None
    assert (criteria.true, criteria.false) == (yes, no)


def test_the_decision_model_has_the_turn_timeout() -> None:
    assert _model(_refusal).timeout == pytest.approx(42.0)


def test_langchain_typesafe_is_pinned() -> None:
    """The ticket's criterion; green since MKC-46 (a guard)."""
    dependencies = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["dependencies"]
    assert "langchain-typesafe==0.1.0" in dependencies
