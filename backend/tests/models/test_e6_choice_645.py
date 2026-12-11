"""MKC-645: the production roles use the models E6 chose (decision 302).

Fable's decision for the user from the merged E6 reports of 10.12.2026: extract_vision uses GPT-6
Luna, infer_lbs GPT-6 Sol, both via OpenRouter, with their prices. The gold drafts stay another
family than extraction (decision 88).
"""

from mkc.api.models_admin import family
from mkc.models.config import load_models_config


def test_extraction_and_lbs_reasons_use_the_e6_choice() -> None:
    config = load_models_config()
    roles = {
        r: (config.roles[r].provider, config.roles[r].model)
        for r in ("extract_vision", "infer_lbs")
    }
    assert roles == {
        "extract_vision": ("openrouter", "openai/gpt-6-luna"),
        # MKC-365: decision 339 moves infer_lbs to Grok 4.5 (test_bakeoff_choice_365.py)
        "infer_lbs": ("openrouter", "x-ai/grok-4.5"),
    }
    prices = config.prices["openrouter"]
    assert (prices["openai/gpt-6-luna"].input, prices["openai/gpt-6-luna"].output) == (0.2, 1.0)
    assert (prices["openai/gpt-6-sol"].input, prices["openai/gpt-6-sol"].output) == (4.0, 20.0)


def test_gold_drafts_stay_another_family_than_extraction() -> None:
    config = load_models_config()
    gold, extract = config.roles["gold_draft"], config.roles["extract_vision"]
    assert family(gold.provider, gold.model) != family(extract.provider, extract.model)
