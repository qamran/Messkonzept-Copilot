"""MKC-620.2: the `e6_judge` role (Claude Fable 5.2 on the Claude API, the user, 09.12.2026)
and the rule that a judge never grades a candidate of its own family (the rule of the E3 and
E7 judges, design section 10).
"""

import pytest

from mkc.models.config import DEFAULT_MODELS_FILE, Price, load_models_config


def test_the_e6_judge_role_is_fable_on_the_claude_api() -> None:
    config = load_models_config(DEFAULT_MODELS_FILE)
    judge = config.roles["e6_judge"]
    assert (judge.provider, judge.model) == ("anthropic", "claude-fable-5-2")
    price = config.prices["anthropic"]["claude-fable-5-2"]
    assert (price.input, price.output) == (8.0, 40.0)
    assert price.source
    assert judge.effort in ("low", "medium")
    assert judge.max_output_tokens is not None and judge.max_output_tokens > 0


def test_the_models_page_lists_the_e6_judge_as_a_judge() -> None:
    from mkc.api.models_admin import JUDGED

    assert set(JUDGED["e6_judge"]) == {"extract_vision", "infer_lbs"}


def test_the_prompt_catalog_has_the_e6_judge_prompt() -> None:
    from mkc.models.prompt_catalog import BY_ID

    prompt = BY_ID["e6_judge"].load()
    assert prompt.version == "e6_judge.v2"  # MKC-661
    assert "e6_judge" in BY_ID["e6_judge"].roles


@pytest.mark.parametrize(
    ("provider", "model"),
    [("anthropic", "claude-haiku-5-5"), ("openrouter", "anthropic/claude-sonnet-5.5")],
)
def test_a_candidate_of_the_judges_family_is_refused(provider: str, model: str) -> None:
    from mkc.eval import e6_judge
    from mkc.eval.e6 import Candidate

    candidate = Candidate(
        provider=provider, model=model, price=Price(input=1, output=1, source="test")
    )
    with pytest.raises(ValueError, match="family"):
        e6_judge.check_family(("anthropic", "claude-fable-5-2"), [candidate])


def test_candidates_of_other_families_pass() -> None:
    from mkc.eval import e6_judge
    from mkc.eval.e6 import Candidate

    others = [
        Candidate(provider="openrouter", model="google/gemini-3.8-flash",
                  price=Price(input=1, output=1, source="test")),
        Candidate(provider="meta", model="muse-wonder-1.0",
                  price=Price(input=1, output=1, source="test")),
    ]  # fmt: skip
    e6_judge.check_family(("anthropic", "claude-fable-5-2"), others)
