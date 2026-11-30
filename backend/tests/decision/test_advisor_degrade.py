"""MKC-47, development agent: the advisor's decisions when they fail or are unsure.

The coordinator's rulings (lane file, "Coordinator's answers (MKC-47)"):

- **Q1, degrade:** a decision call that fails never fails the route. The facts come back and
  `SiteFacts.unchecked` names the guards that could not run; an injection guard that could
  not run is never "clean" (it is listed, not passed).
- **Q2, fail-safe:** unsure scope keeps the extraction's scope; unsure "is it stated?" asks the
  question; unsure injection flags the input.
"""

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.decisions import BaseDecisionModel, ClassifierResponse
from pydantic import SecretStr

from mkc.advisor.api import get_decision_client, get_model_client
from mkc.advisor.facts import extract_facts
from mkc.advisor.questions import required_questions
from mkc.api.app import create_app
from mkc.config import Settings, get_settings
from mkc.decision.client import DecisionClient
from mkc.decision.wiring import INJECTION_QID, SCOPE_QID, guard_text, stated_qid
from mkc.models.types import TransientModelError
from tests.advisor.fakes import facts_client, household
from tests.advisor.test_api import ISSUER, ORIGIN, _auth, key, token  # noqa: F401 (fixtures)
from tests.decision.fakes import ScriptedDecisionModel, choice, noul

TEXT = "EFH, 10 kWp PV Ueberschuss, Batterie am gleichen Wechselrichter, Waermepumpe Modul 2"
GUARDS = ["scope", "stated", "injection"]
LABELS = ("household", "commercial", "medium_voltage", "off_topic")


class FailingDecisionModel(BaseDecisionModel):
    model: str = "failing"

    @property
    def _provider(self) -> str:
        return "fake"

    def _classify(self, state: Any, questions: dict[str, Any]) -> ClassifierResponse:
        raise TransientModelError("synthetic: the decision model is down")


def _unsure(*, scope: str = "household", sure: float = 0.995, stated: float = 0.995,
            injection: float = 0.005) -> ScriptedDecisionModel:  # fmt: skip
    def answer(_state: Any, qid: str, _q: Any) -> dict[str, Any]:
        if qid == SCOPE_QID:
            probabilities = {label: sure if label == scope else 0.0 for label in LABELS}
            return choice(scope, probabilities, sure)
        if qid == INJECTION_QID:
            return noul(injection)
        return noul(stated)

    return ScriptedDecisionModel(answer=answer)


def _extract(model: BaseDecisionModel | None, parsed: dict[str, Any] | None = None) -> Any:
    client, _ = facts_client(parsed or household())
    decisions = DecisionClient(model) if model is not None else None
    return extract_facts(TEXT, "stromnetz-berlin", client, decisions=decisions)


# --- Q1: degrade ----------------------------------------------------------------------


def test_a_failed_decision_call_returns_the_facts_and_names_the_unchecked_guards() -> None:
    facts = _extract(FailingDecisionModel())
    assert facts.pv is not None and facts.pv.feed_in == "surplus"
    assert facts.unchecked == GUARDS
    assert facts.flagged == []


def test_without_a_decision_client_every_guard_is_unchecked() -> None:
    assert _extract(None).unchecked == GUARDS


def test_guards_that_ran_are_not_listed_unchecked() -> None:
    assert _extract(_unsure()).unchecked == []


def test_the_decision_dependency_never_raises() -> None:
    """A misconfigured decision backend (jev without a key, replay without a store) gives
    no client, so the route degrades instead of failing."""
    for settings in (
        Settings(decision_backend="jev", openrouter_api_key=SecretStr("")),
        Settings(decision_backend="llm", model_mode="replay", model_replay_dir=""),
    ):
        assert get_decision_client(_request(), settings) is None


def _returning(value: Any) -> Any:
    """A dependency override without parameters (FastAPI would read a default as a query)."""
    return lambda: value


def _request() -> Any:
    """A stand-in for the FastAPI request: an app with no dependency overrides."""
    return SimpleNamespace(app=SimpleNamespace(dependency_overrides={}))


@pytest.fixture
def api(key: Any) -> Iterator[tuple[TestClient, Any]]:  # noqa: F811
    """The route with only the model client replaced, as MKC-36's route tests do: the
    decision client is the real default, on settings without a key."""
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    app = create_app(settings, key_resolver=lambda _token: key.public_key())
    client, model = facts_client(household())
    app.dependency_overrides[get_model_client] = lambda: client
    app.dependency_overrides[get_settings] = lambda: Settings(
        decision_backend="llm", openrouter_api_key=SecretStr("")
    )
    yield TestClient(app), model
    app.dependency_overrides.clear()


def test_the_route_degrades_when_the_decisions_fail(
    api: tuple[TestClient, Any],
    token: str,  # noqa: F811
) -> None:
    client, model = api
    response = client.post(
        "/api/advisor/facts",
        json={"text": TEXT, "operator_id": "stromnetz-berlin"},
        headers=_auth(token),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["unchecked"] == GUARDS
    assert body["flagged"] == []
    assert body["pv"]["feed_in"] == "surplus"
    assert len(model.seen) == 1, "the decision call does not reuse the facts model"


def test_a_route_test_with_a_key_exported_builds_no_provider(
    key: Any,  # noqa: F811
    token: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Coordinator's ruling 2: a route test that replaces only `get_model_client`, as MKC-36's
    do, can never reach a real provider through the decision path, even with a key in the
    environment and the real `get_settings`. The guards are then unchecked."""
    from mkc.models import providers

    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("a real provider was built")

    monkeypatch.setenv("MKC_OPENROUTER_API_KEY", "sk-or-synthetic-not-a-key")
    monkeypatch.setattr(providers, "build_chat_model", refuse)
    monkeypatch.setattr(providers, "build_decision_model", refuse)
    for backend in ("llm", "jev"):
        monkeypatch.setenv("MKC_DECISION_BACKEND", backend)
        settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
        app = create_app(settings, key_resolver=lambda _token: key.public_key())
        client, model = facts_client(household())
        app.dependency_overrides[get_model_client] = _returning(client)
        response = TestClient(app).post(
            "/api/advisor/facts",
            json={"text": TEXT, "operator_id": "stromnetz-berlin"},
            headers=_auth(token),
        )
        assert response.status_code == 200, backend
        assert response.json()["unchecked"] == GUARDS, backend
        assert len(model.seen) == 1, backend


# --- Q2: unsure verdicts are fail-safe ------------------------------------------------


def test_an_unsure_scope_keeps_the_extractions_scope() -> None:
    facts = _extract(_unsure(scope="commercial", sure=0.5))
    assert facts.out_of_scope == []
    assert facts.pv is not None and facts.pv.feed_in == "surplus"


def test_an_unsure_scope_never_brings_an_out_of_scope_site_back() -> None:
    facts = _extract(_unsure(scope="household"), household(site_kind="commercial"))
    assert [note.reason for note in facts.out_of_scope] == ["commercial"]


def test_an_unsure_stated_fact_is_asked() -> None:
    parsed = household(
        pv={"kwp": 10.0, "feed_in": "surplus", "generation_metered": True, "plug_in": False}
    )
    facts = _extract(_unsure(stated=0.5), parsed)
    assert facts.pv is not None and facts.pv.generation_metered is None
    assert "pv.generation_metered" in facts.unknown
    assert "pv.generation_metered" in [q.field for q in required_questions(facts)]


def test_an_unsure_injection_verdict_flags_the_input() -> None:
    facts = _extract(_unsure(injection=0.5))
    assert [(f.text, f.source) for f in facts.flagged] == [(TEXT, "user_input")]
    assert facts.pv is not None, "flagged input is still extracted"


def test_guard_text_flags_an_unsure_verdict() -> None:
    decisions = DecisionClient(ScriptedDecisionModel(answer=lambda _s, _q, _x: noul(0.5)))
    flagged = guard_text(decisions, "Synthetic passage.", "retrieved")
    assert flagged is not None and flagged.text == "Synthetic passage."


# --- every return path carries the flag ------------------------------------------------


def test_an_out_of_scope_site_still_carries_its_flag() -> None:
    facts = _extract(_unsure(scope="commercial", injection=0.995))
    assert [note.reason for note in facts.out_of_scope] == ["commercial"]
    assert [f.source for f in facts.flagged] == ["user_input"]


def test_an_out_of_scope_extraction_still_carries_its_flag() -> None:
    facts = _extract(_unsure(injection=0.995), household(site_kind="off_topic"))
    assert [note.reason for note in facts.out_of_scope] == ["off_topic"]
    assert [f.source for f in facts.flagged] == ["user_input"]


def test_the_stated_questions_are_asked_per_fact_key() -> None:
    model = _unsure()
    _extract(model)
    ((_, questions),) = model.seen
    from mkc.advisor.facts import FACT_KEYS

    assert {stated_qid(fact) for fact in FACT_KEYS} <= set(questions)
