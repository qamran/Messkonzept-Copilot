"""MKC-47, review FAIL B1: any failure of the decision call degrades the facts route.

Decision 97 (3) and the coordinator's Q1: after a successful extraction, a decision call
that fails (a provider error of any HTTP status, or a reply that cannot be read, such as a
NaN) gives the facts with all three guards in `unchecked`, on both backends, through
`POST /api/advisor/facts`. The decision clients are built as `from_settings` builds them.
A bug in our own code still surfaces (the last test).
"""

from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from mkc.advisor.api import get_decision_client, get_model_client
from mkc.api.app import create_app
from mkc.config import Settings
from mkc.decision.client import DecisionClient
from mkc.models import providers
from mkc.models.client import ModelClient
from tests.advisor.fakes import facts_client, household
from tests.advisor.test_api import ISSUER, ORIGIN, _auth, key, token  # noqa: F401 (fixtures)
from tests.decision.llm_fakes import EchoStructuredChatModel
from tests.models.fakes import ai, fake
from tests.models.test_client import Built, config

TEXT = "EFH, 10 kWp PV Ueberschuss, Batterie am gleichen Wechselrichter, Waermepumpe Modul 2"
GUARDS = ["scope", "stated", "injection"]


class ProviderHttpError(Exception):
    """A provider SDK's HTTP error as `classify_error` sees one: a `status_code` only."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"synthetic HTTP {status_code}")
        self.status_code = status_code


Post = Callable[[DecisionClient], Any]


@pytest.fixture
def post(key: Any, token: str) -> Post:  # noqa: F811
    def run(decisions: DecisionClient) -> Any:
        settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
        app = create_app(settings, key_resolver=lambda _token: key.public_key())
        client, _ = facts_client(household())
        app.dependency_overrides[get_model_client] = _returning(client)
        app.dependency_overrides[get_decision_client] = _returning(decisions)
        return TestClient(app, raise_server_exceptions=False).post(
            "/api/advisor/facts",
            json={"text": TEXT, "operator_id": "stromnetz-berlin"},
            headers=_auth(token),
        )

    return run


def _returning(value: Any) -> Any:
    return lambda: value


def _llm(chat: Any) -> DecisionClient:
    """The default backend as the app builds it: `from_settings` over a `ModelClient` with the
    provider classifier, whose chat model is `chat`."""
    model_client = ModelClient(config(), Built(chat), classify=providers.classify_error)
    return DecisionClient.from_settings(Settings(decision_backend="llm"), model_client=model_client)


def _degraded(response: Any) -> None:
    assert response.status_code == 200, response.text[:200]
    body = response.json()
    assert body["unchecked"] == GUARDS
    assert body["flagged"] == []
    assert body["pv"]["feed_in"] == "surplus", "the extracted facts come back"


@pytest.mark.parametrize("status", [400, 403, 404, 422])
def test_a_provider_error_on_the_llm_backend_degrades(post: Post, status: int) -> None:
    _degraded(post(_llm(fake(ai("unused"), error=ProviderHttpError(status)))))


def test_a_nan_from_the_llm_fallback_degrades(post: Post) -> None:
    _degraded(post(_llm(EchoStructuredChatModel(responses=[ai("unused")], number=float("nan")))))


def test_an_infinite_number_from_the_llm_fallback_degrades(post: Post) -> None:
    _degraded(post(_llm(EchoStructuredChatModel(responses=[ai("unused")], number=float("inf")))))


@pytest.mark.parametrize("status", [400, 403, 422])
def test_a_provider_error_on_the_jev_backend_degrades(
    post: Post, status: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    def reply(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, json={"error": "synthetic"})

    settings = Settings(decision_backend="jev", openrouter_api_key=SecretStr("or-key"))
    model = providers.build_decision_model(
        settings, http_client=httpx2.Client(transport=httpx2.MockTransport(reply))
    )
    monkeypatch.setattr(providers, "build_decision_model", lambda *_a, **_k: model)
    _degraded(post(DecisionClient.from_settings(settings)))


def test_a_bug_in_our_own_code_still_surfaces(post: Post) -> None:
    """Narrow catching: an exception that is no provider or reply error (here a plain
    `ValueError` with no HTTP status) is not swallowed; the route fails loudly."""
    response = post(_llm(fake(ai("unused"), error=ValueError("synthetic bug"))))
    assert response.status_code == 500
