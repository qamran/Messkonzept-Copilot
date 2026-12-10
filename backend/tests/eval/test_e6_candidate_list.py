"""MKC-620.4: the E6 candidates the user chose (09.12.2026), one file per provider.

- `extract_vision`: Gemini 3.8 Flash, DeepSeek V4.1 Flash, Mistral Large 4, Gemini 3.5
  Flash-Lite (free tier), Muse Spark 1.3, Muse Wonder 1.0, GPT-6 Luna (it takes images:
  OpenRouter's model data).
- `infer_lbs`: Gemini 3.8 Flash, DeepSeek V4.1 Flash, DeepSeek V4 Pro, Muse Spark 1.3, Muse
  Wonder 1.0, GPT-6 Luna, GPT-6 Sol.
- MKC-637 (the user, 10.12.2026): DeepSeek and Mistral in place of Llama 4 Maverick and
  Scout (refused by the OpenRouter workspace guardrail).
- Out: every Claude model (the judge's family) and `typesafe/jev-router`.
- `candidates.yaml` is the full list (the Models page reads it); `candidates-<provider>.yaml`
  splits it, so each provider's run has its own `--max-eur`.
"""

from pathlib import Path

from mkc.eval.e6 import CANDIDATES_FILE, load_candidates

FOLDER = CANDIDATES_FILE.parent

EXTRACT = {
    "openrouter:google/gemini-3.8-flash",
    "openrouter:deepseek/deepseek-v4.1-flash-20260910",
    "openrouter:mistralai/mistral-large-4-0-20261006",
    "gemini:gemini-3.5-flash-lite",
    "meta:muse-spark-1.3",
    "meta:muse-wonder-1.0",
    "openrouter:openai/gpt-6-luna",
}
INFER = {
    "openrouter:google/gemini-3.8-flash",
    "openrouter:deepseek/deepseek-v4.1-flash-20260910",
    "openrouter:deepseek/deepseek-v4-pro-20260423",
    "meta:muse-spark-1.3",
    "meta:muse-wonder-1.0",
    "openrouter:openai/gpt-6-luna",
    "openrouter:openai/gpt-6-sol",
}


def _ids(path: Path) -> dict[str, set[str]]:
    found = load_candidates(path)
    return {role: {c.id for c in cands} for role, cands in found.roles.items()}


def test_the_full_list_is_the_users_choice() -> None:
    assert _ids(CANDIDATES_FILE) == {"extract_vision": EXTRACT, "infer_lbs": INFER}


def test_every_candidate_has_a_price_and_its_source() -> None:
    for cands in load_candidates(CANDIDATES_FILE).roles.values():
        for c in cands:
            assert c.price is not None and c.price.source, c.id


def test_the_new_prices() -> None:
    prices = {
        c.id: (c.price.input, c.price.output)
        for cands in load_candidates(CANDIDATES_FILE).roles.values()
        for c in cands
        if c.price is not None
    }
    assert prices["openrouter:openai/gpt-6-luna"] == (0.2, 1.0)
    assert prices["openrouter:openai/gpt-6-sol"] == (4.0, 20.0)
    assert prices["meta:muse-wonder-1.0"] == (4.0, 20.0)
    # MKC-637: the highest endpoint price (an upper bound), read 10.12.2026
    assert prices["openrouter:deepseek/deepseek-v4.1-flash-20260910"] == (0.58, 2.4)
    assert prices["openrouter:mistralai/mistral-large-4-0-20261006"] == (0.7, 2.1)
    assert prices["openrouter:deepseek/deepseek-v4-pro-20260423"] == (1.95, 3.9)


def test_the_image_check_is_cited() -> None:
    text = CANDIDATES_FILE.read_text(encoding="utf-8")
    assert "input_modalities" in text


def test_the_provider_files_split_the_full_list() -> None:
    full = load_candidates(CANDIDATES_FILE)
    union: dict[str, set[str]] = {}
    for provider in ("openrouter", "meta", "gemini"):
        part = load_candidates(FOLDER / f"candidates-{provider}.yaml")
        assert (part.split, list(part.keys)) == (full.split, list(full.keys))
        for role, cands in part.roles.items():
            assert {c.provider for c in cands} == {provider}
            union.setdefault(role, set()).update(c.id for c in cands)
    assert union == _ids(CANDIDATES_FILE)
