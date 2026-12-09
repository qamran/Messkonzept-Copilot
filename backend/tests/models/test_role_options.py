"""MKC-620.2: a role in `models.yaml` may set `effort` and `max_output_tokens` (the E6 judge,
Fable 5.2: low or medium effort and an output limit, the user's choices of 09.12.2026).

- Both are optional; a role without them is built and keyed exactly as before.
- `ModelClient` applies them to the provider model only when it can take them (a chat model
  with `output_config` and `max_tokens` fields, as `ChatAnthropic`); any other model with an
  option set is a `ModelConfigError`, never a call that silently ignores the option.
- The replay key names them when set, so a reply recorded at one effort never answers
  another.
"""

from typing import Any

import pytest
from pydantic import Field

from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.replay import replay_key
from mkc.models.types import Message, ModelConfigError
from tests.models.fakes import FakeChatModel, ai


class OptionsModel(FakeChatModel):
    """A fake with the two fields `ChatAnthropic` has."""

    output_config: dict[str, Any] | None = None
    max_tokens: int | None = Field(default=None)
    sent: list[tuple[Any, Any]] = Field(default_factory=list)

    def _generate(self, messages: Any, *args: Any, **kwargs: Any) -> Any:
        self.sent.append((self.output_config, self.max_tokens))
        return super()._generate(messages, *args, **kwargs)


def _config(**judge: Any) -> ModelsConfig:
    from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config

    data = load_models_config(DEFAULT_MODELS_FILE).model_dump()
    data["roles"]["judge"] = {"provider": "anthropic", "model": "claude-haiku-5-5", **judge}
    return ModelsConfig.model_validate(data)


def test_a_role_takes_effort_and_an_output_limit() -> None:
    config = _config(effort="low", max_output_tokens=2000)
    assert config.roles["judge"].effort == "low"
    assert config.roles["judge"].max_output_tokens == 2000


@pytest.mark.parametrize("bad", [{"effort": "turbo"}, {"max_output_tokens": 0}])
def test_a_bad_option_is_refused(bad: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        _config(**bad)


def test_the_client_applies_the_options() -> None:
    built: list[OptionsModel] = []

    def factory(provider: Any, model: str, timeout: float) -> OptionsModel:
        built.append(OptionsModel(responses=[ai("ok")]))
        return built[-1]

    client = ModelClient(_config(effort="medium", max_output_tokens=1500), factory)
    client.chat("judge", [Message(role="user", content="hi")])
    assert built[0].sent == [({"effort": "medium"}, 1500)]


def test_a_model_that_cannot_take_an_option_is_refused() -> None:
    client = ModelClient(
        _config(effort="low"), lambda p, m, t: FakeChatModel(responses=[ai("ok")])
    )
    with pytest.raises(ModelConfigError):
        client.chat("judge", [Message(role="user", content="hi")])


def test_a_role_without_options_keeps_its_replay_key() -> None:
    messages = [Message(role="user", content="hi")]
    plain = replay_key(role="judge", model_id="a:b", method="chat", messages=messages,
                       tools=(), schema=None)  # fmt: skip
    same = replay_key(role="judge", model_id="a:b", method="chat", messages=messages,
                      tools=(), schema=None, options=None)  # fmt: skip
    low = replay_key(role="judge", model_id="a:b", method="chat", messages=messages,
                     tools=(), schema=None, options={"effort": "low"})  # fmt: skip
    high = replay_key(role="judge", model_id="a:b", method="chat", messages=messages,
                      tools=(), schema=None, options={"effort": "high"})  # fmt: skip
    assert plain == same
    assert len({plain, low, high}) == 3
