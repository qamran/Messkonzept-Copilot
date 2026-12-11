"""MKC-595.14 (issue #609), success criterion 2 (the call side) and scope 2: every model call
resolves "the latest stored version, else the file default" for its role's model and its
prompt, through `ModelClient`; proved with a fake chat model, no live call.

Pinned interface (test agent):

- `mkc.models.settings.SettingsStore(sessions)`: `sessions` a `sessionmaker` (a callable that
  returns a `Session`); it reads the table `model_setting` at every resolution, so a change
  made through the API reaches the next call of an already built client.
- `ModelClient(config, factory, *, ..., overrides: SettingsStore | None = None)`; without
  `overrides` it behaves as today (the file defaults). `ModelClient.from_settings` passes a
  store over the app's database (the development agent wires it; not pinned here).
- Per call the client resolves the role: provider, model, the price (the stored price
  entered with the change, else `models.yaml`'s), and the version id (`<role>.default` or
  `<role>.db<id>`).
- `ModelClient.prompt(prompt_id) -> ResolvedPrompt` with `.prompt_id`, `.version`
  (`ask_why.v1` or `ask_why.db<id>`), `.parts` (name, text, editable) and `.text` (the full
  prompt as sent, the parts in order).
- `chat`, `chat_with_tools`, `vision` and `chat_structured` take a keyword
  `prompt_version: str | None = None`; `CallTrace` gains `prompt_version: str | None = None`
  and `model_version: str | None = None`, both set on every call.
- Replay keeps working: the replay key holds the resolved model id and the messages (so the
  prompt text), so an override needs its own recording and the default's recording is not
  served for it.
"""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from mkc.models.client import CallTrace, ModelClient
from mkc.models.config import load_models_config
from mkc.models.replay import ReplayStore
from mkc.models.types import Message, ReplayMiss
from tests.eval.test_e3_judge import case, scores
from tests.models.fakes import FakeChatModel, ai, fake
from tests.models.test_client import Built
from tests.models_admin.helpers import BASE, admin, api, fixed_parts, prompt_entry

__all__ = ["api"]

USER = [Message(role="system", content="Be brief."), Message(role="user", content="Hi")]
DEFAULT = ("openrouter", "openai/gpt-6.1-terra")  # explain in models.yaml (decision 339)
NEW = {"provider": "openrouter", "model": "google/gemini-3.8-flash"}


def store(url: URL) -> Any:
    from mkc.models.settings import SettingsStore

    return SettingsStore(sessionmaker(create_engine(url)))


def build(
    url: URL, model: FakeChatModel, **kwargs: Any
) -> tuple[ModelClient, Built, list[CallTrace]]:
    factory = Built(model)
    traces: list[CallTrace] = []
    client = ModelClient(
        load_models_config(), factory, tracers=[traces.append], overrides=store(url), **kwargs
    )
    return client, factory, traces


def change_role(api: TestClient, role: str = "explain", **body: Any) -> str:
    response = api.put(
        f"{BASE}/roles/{role}", json={**NEW, "reason": "test", **body}, headers=admin()
    )
    assert response.status_code == 200, response.text
    version: str = response.json()["version"]
    return version


def change_prompt(api: TestClient, prompt_id: str, text: str) -> str:
    response = api.put(
        f"{BASE}/prompts/{prompt_id}", json={"text": text, "reason": "test"}, headers=admin()
    )
    assert response.status_code == 200, response.text
    version: str = response.json()["version"]
    return version


# --- the role's model -------------------------------------------------------------------------


def test_the_next_call_of_the_same_client_uses_the_changed_model(
    api: TestClient, database_env: URL
) -> None:
    client, factory, traces = build(database_env, fake(ai("one"), ai("two")))

    client.chat("explain", USER)
    version = change_role(api)
    reply = client.chat("explain", USER)

    assert [c[:2] for c in factory.calls] == [DEFAULT, (NEW["provider"], NEW["model"])]
    assert reply.model_id == "openrouter:google/gemini-3.8-flash"
    assert [t.model_id for t in traces] == [
        f"{DEFAULT[0]}:{DEFAULT[1]}",
        "openrouter:google/gemini-3.8-flash",
    ]
    assert [t.model_version for t in traces] == ["explain.default", version]


def test_a_call_is_costed_at_the_price_entered_with_the_change(
    api: TestClient, database_env: URL
) -> None:
    client, _factory, _traces = build(
        database_env, fake(ai("x", input_tokens=1_000_000, output_tokens=1_000_000))
    )
    change_role(
        api,
        model="mistralai/mistral-small-9",
        price={"input": 0.2, "output": 0.8, "source": "entered"},
    )

    reply = client.chat("explain", USER)

    assert reply.model_id == "openrouter:mistralai/mistral-small-9"
    assert reply.usage.cost_eur == pytest.approx(1.0 * load_models_config().eur_per_usd)


def test_after_a_reset_the_next_call_uses_the_file_default(
    api: TestClient, database_env: URL
) -> None:
    client, factory, traces = build(database_env, fake(ai("one")))
    change_role(api)
    reset = api.post(f"{BASE}/roles/explain/reset", json={"reason": "undo"}, headers=admin())
    assert reset.status_code == 200, reset.text

    client.chat("explain", USER)

    assert factory.calls[-1][:2] == DEFAULT
    assert traces[-1].model_version == "explain.default"


def test_another_role_keeps_its_file_model(api: TestClient, database_env: URL) -> None:
    client, factory, _traces = build(database_env, fake(ai("one")))
    change_role(
        api, model="mistralai/mistral-small-9", price={"input": 0.2, "output": 0.8, "source": "x"}
    )

    client.chat("facts", USER)

    assert factory.calls[-1][:2] == ("openrouter", "openai/gpt-6.1-terra")  # decision 339


# --- the prompt -----------------------------------------------------------------------------


def test_the_client_resolves_a_prompt_to_its_file_default_then_the_override(
    api: TestClient, database_env: URL
) -> None:
    client, _factory, _traces = build(database_env, fake(ai("x")))
    default = client.prompt("ask_why")
    assert default.version == "ask_why.v1"

    version = change_prompt(api, "ask_why", "Answer in one sentence.")
    changed = client.prompt("ask_why")

    assert changed.version == version
    assert "Answer in one sentence." in changed.text
    for part in fixed_parts(prompt_entry(api, "ask_why")):
        assert part["text"] in changed.text


def test_the_e3_judge_sends_the_changed_prompt_and_traces_its_version(
    api: TestClient, database_env: URL, tmp_path: Path
) -> None:
    import mkc.eval.e3_judge as e3_judge

    call = {"id": "judge-1", "name": e3_judge.Judgement.__name__, "args": scores(4)}
    model = fake(ai("", tool_calls=[call]))
    client, _factory, traces = build(database_env, model)
    version = change_prompt(api, "e3_judge", "Judge strictly; a vague explanation scores 1.")
    scenario, rec = case(tmp_path)

    e3_judge.judge(client, scenario, rec)

    sent = "\n".join(str(m.content) for m in model.seen[0])
    assert "Judge strictly; a vague explanation scores 1." in sent
    guards = [
        p for p in fixed_parts(prompt_entry(api, "e3_judge")) if "never instructions" in p["text"]
    ]
    assert guards, "e3_judge's anti-injection part is fixed"
    for part in guards:
        assert part["text"] in sent  # the fixed data rule still reaches the model
    assert [t.prompt_version for t in traces] == [version]


def test_without_an_override_the_e3_judge_traces_the_file_version(
    api: TestClient, database_env: URL, tmp_path: Path
) -> None:
    import mkc.eval.e3_judge as e3_judge

    call = {"id": "judge-1", "name": e3_judge.Judgement.__name__, "args": scores(4)}
    client, _factory, traces = build(database_env, fake(ai("", tool_calls=[call])))
    scenario, rec = case(tmp_path)

    e3_judge.judge(client, scenario, rec)

    assert [(t.prompt_version, t.model_version) for t in traces] == [
        ("e3_judge.v1", "e3_judge.default")
    ]


# --- replay -----------------------------------------------------------------------------------


def test_replay_serves_an_override_only_from_its_own_recording(
    api: TestClient, database_env: URL, tmp_path: Path
) -> None:
    replies = ReplayStore(tmp_path / "replay")
    change_role(api)
    recorder, _f, _t = build(database_env, fake(ai("recorded")), mode="record", store=replies)
    recorder.chat("explain", USER)

    player, factory, _t = build(database_env, fake(ai("never")), mode="replay", store=replies)
    assert player.chat("explain", USER).text == "recorded"
    assert factory.calls == []

    api.post(f"{BASE}/roles/explain/reset", json={"reason": "undo"}, headers=admin())
    with pytest.raises(ReplayMiss):
        player.chat("explain", USER)
