"""MKC-47 (feature 66): the LLM fallback and the backend switch `MKC_DECISION_BACKEND`.

`DecisionClient.from_settings(settings, *, model_client=None)` builds the configured backend:
`llm` (the default, decision 69) answers through `ModelClient.chat_structured` on the role
`decide` with `method="json_schema"` (ADR 004); `jev` through
`mkc.models.providers.build_decision_model`. Offline: the echo chat model and a scripted
decision model stand in for the providers.
"""

import importlib
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from pydantic import BaseModel, SecretStr

from mkc.config import Settings
from mkc.models.types import Message
from tests.decision.fakes import ScriptedDecisionModel, noul
from tests.decision.llm_fakes import llm_client

STATE = "Synthetic household site: one PV system (9.8 kWp), one heat pump, one meter."
SEGMENTS = {"household": "A private household.", "commercial": "A business on low voltage."}


def _client() -> ModuleType:
    return importlib.import_module("mkc.decision.client")


def _jev_must_not_be_built(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("the jev backend was built")

    monkeypatch.setattr("mkc.models.providers.build_decision_model", refuse)


def test_fallback_switch_routes_to_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """`llm` answers through the chat model on the role `decide`; `jev` through the decision
    model. The backend not chosen sees no call."""
    # llm: the chat model answers, the decision model is never built.
    _jev_must_not_be_built(monkeypatch)
    model_client, chat, traces = llm_client(number=0.9)
    llm = _client().DecisionClient.from_settings(
        Settings(decision_backend="llm"), model_client=model_client
    )
    assert llm.noul("Does the site have a PV system?", STATE) > 0.5
    assert [(t.role, t.method) for t in traces] == [("decide", "chat_structured")]
    assert len(chat.seen) == 1

    # jev: the decision model answers, the chat model sees nothing.
    jev_model = ScriptedDecisionModel(answer=lambda _s, _q, _x: noul(0.2))
    built: list[Settings] = []

    def build(settings: Settings, **_kwargs: Any) -> ScriptedDecisionModel:
        built.append(settings)
        return jev_model

    monkeypatch.setattr("mkc.models.providers.build_decision_model", build)
    model_client, chat, traces = llm_client(number=0.9)
    settings = Settings(decision_backend="jev", openrouter_api_key=SecretStr("or-key"))
    jev = _client().DecisionClient.from_settings(settings, model_client=model_client)
    assert jev.noul("Does the site have a PV system?", STATE) == pytest.approx(0.2)
    assert built == [settings]
    assert len(jev_model.seen) == 1
    assert chat.seen == [] and traces == []


def test_the_default_backend_is_the_llm_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """Decision 69: the default stays `llm` while ZDR on the Jev path is not proven."""
    monkeypatch.delenv("MKC_DECISION_BACKEND", raising=False)
    _jev_must_not_be_built(monkeypatch)
    model_client, _, traces = llm_client(number=0.1)
    client = _client().DecisionClient.from_settings(Settings(), model_client=model_client)
    assert client.noul("Does the site have a wallbox?", STATE) < 0.5
    assert [t.role for t in traces] == ["decide"]


def test_the_fallback_asks_for_json_schema_structured_output() -> None:
    model_client, chat, _ = llm_client(number=0.9)
    client = _client().DecisionClient.from_settings(
        Settings(decision_backend="llm"), model_client=model_client
    )
    client.noul("Does the site have a PV system?", STATE)
    assert [kwargs.get("method") for kwargs in chat.structured_kwargs] == ["json_schema"]


def test_the_fallback_answers_choice_and_score() -> None:
    model_client, _, _ = llm_client(number=1.6, label="commercial")
    client = _client().DecisionClient.from_settings(
        Settings(decision_backend="llm"), model_client=model_client
    )
    answer = client.choice("Which segment?", SEGMENTS, STATE)
    assert answer.choice == "commercial"
    assert set(answer.probabilities) <= set(SEGMENTS)

    levels = ["Nothing to check.", "Some fields to check.", "Many fields to check."]
    scored = client.score("How much to check?", levels, STATE)
    assert 0.0 <= scored.score <= len(levels) - 1
    assert scored.score == pytest.approx(1.6, abs=0.5)


def test_the_fallback_wraps_the_state_as_data() -> None:
    """The state is untrusted (design section 10): it reaches the model only in a user
    message, never in the system prompt."""
    model_client, chat, _ = llm_client(number=0.9)
    client = _client().DecisionClient.from_settings(
        Settings(decision_backend="llm"), model_client=model_client
    )
    marker = "SYNTHETIC-STATE-7f3a"
    client.noul("Is a PV system named?", f"{STATE} {marker}")
    ((*messages,),) = chat.seen
    system = [m for m in messages if m.type == "system"]
    users = [m for m in messages if m.type == "human"]
    assert users and any(marker in str(m.content) for m in users)
    assert not any(marker in str(m.content) for m in system)


# --- the grants of ruling 2: the role and `chat_structured(method=...)` -----------------


class _Verdict(BaseModel):
    ok: bool


def test_chat_structured_passes_method_on() -> None:
    model_client, chat, _ = llm_client(number=0.9)
    messages = [Message(role="user", content="Synthetic text.")]
    model_client.chat_structured("facts", messages, _Verdict, method="json_schema")
    assert chat.structured_kwargs[-1].get("method") == "json_schema"


def test_chat_structured_keeps_its_default_method() -> None:
    """Without `method`, nothing changes for the existing callers (MKC-36's facts call)."""
    model_client, chat, _ = llm_client(number=0.9)
    model_client.chat_structured("facts", [Message(role="user", content="x")], _Verdict)
    assert chat.structured_kwargs[-1].get("method") is None


def test_the_decide_role_is_configured() -> None:
    from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
    from mkc.models.types import ROLES

    assert "decide" in ROLES
    target = load_models_config(Path(DEFAULT_MODELS_FILE)).roles["decide"]
    assert (target.provider, target.model) == ("openrouter", "google/gemini-3.5-flash-lite")
