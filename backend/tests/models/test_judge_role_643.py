"""MKC-643: no model role names a model the OpenRouter workspace refuses.

The user's OpenRouter guardrail refuses Llama 4 (production judge smoke Job, 10.12.2026), so
the reserved `judge` role (no code calls it; E3 and E7 use `e3_judge` and `e7_judge`) uses
Mistral Large 4, from the user's list of allowed models, with its price.
"""

from mkc.models.config import load_models_config


def test_the_judge_role_is_mistral_large_4_with_a_price() -> None:
    config = load_models_config()
    judge = config.roles["judge"]
    assert (judge.provider, judge.model) == ("openrouter", "mistralai/mistral-large-4-0-20261006")
    price = config.prices["openrouter"][judge.model]
    assert (price.input, price.output) == (0.7, 2.1)


def test_no_role_uses_a_llama_4_model() -> None:
    config = load_models_config()
    assert not [r for r, m in config.roles.items() if "llama-4" in m.model]
