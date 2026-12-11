"""MKC-365: the production roles after the E6 bake-off (decision 339).

Fable's ruling for the user (11.12.2026, from the bake-off reports `11122026130509-e6` and
`11122026130715-e6-judge`): `extract_vision` stays GPT-6 Luna, `infer_lbs` moves to Grok 4.5.
The user's decision of 11.12.2026: `facts` and `explain` move to GPT-6.1 Terra. `decide`, the
judges and the reranker stay. New prices take the highest endpoint price, the basis of the
Luna and Sol entries, so the recorded cost stays an upper bound.
"""

from mkc.gold.draft import model_family
from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config

CHOSEN = {
    "extract_vision": ("openrouter", "openai/gpt-6-luna"),
    "infer_lbs": ("openrouter", "x-ai/grok-4.5"),
    "facts": ("openrouter", "openai/gpt-6.1-terra"),
    "explain": ("openrouter", "openai/gpt-6.1-terra"),
}
UNCHANGED = {
    "decide": ("openrouter", "google/gemini-3.5-flash-lite"),
    "judge": ("openrouter", "mistralai/mistral-large-4-0-20261006"),
    "e3_judge": ("openrouter", "anthropic/claude-haiku-5.5"),
    "e7_judge": ("openrouter", "anthropic/claude-haiku-5.5"),
    "e6_judge": ("anthropic", "claude-fable-5-2"),
    "rerank": ("openrouter", "google/gemini-3.5-flash-lite"),
    "gold_draft": ("openrouter", "anthropic/claude-haiku-5.5"),
}


def _roles(names: dict[str, tuple[str, str]]) -> dict[str, tuple[str, str]]:
    config = load_models_config(DEFAULT_MODELS_FILE)
    return {r: (config.roles[r].provider, config.roles[r].model) for r in names}


def test_the_switched_roles_use_the_bakeoff_choice() -> None:
    assert _roles(CHOSEN) == CHOSEN


def test_decide_and_the_judges_are_unchanged() -> None:
    assert _roles(UNCHANGED) == UNCHANGED


def test_the_new_models_are_priced_at_the_highest_endpoint() -> None:
    prices = load_models_config(DEFAULT_MODELS_FILE).prices["openrouter"]
    assert (prices["x-ai/grok-4.5"].input, prices["x-ai/grok-4.5"].output) == (4.0, 12.0)
    terra = prices["openai/gpt-6.1-terra"]
    assert (terra.input, terra.output) == (2.0, 10.0)
    luna = prices["openai/gpt-6-luna"]
    assert (luna.input, luna.output) == (0.2, 1.0)


def test_the_e7_judge_is_not_of_explains_family() -> None:
    config = load_models_config(DEFAULT_MODELS_FILE)
    explain, judge = config.roles["explain"], config.roles["e7_judge"]
    assert model_family(explain.provider, explain.model) != model_family(
        judge.provider, judge.model
    )
