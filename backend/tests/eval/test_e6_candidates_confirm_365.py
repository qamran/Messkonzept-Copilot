"""MKC-365.1: `candidates-confirm.yaml`, the confirming E6 run of the production roles only.

The first production test Job of MKC-365 runs E6 on the two models the product uses
(decision 302): `extract_vision` and `infer_lbs` as `models.yaml` maps them, nothing else.
The file has the layout of `candidates-openrouter.yaml`: the same split and keys, and each
model's price as that file records it.
"""

from mkc.eval.e6 import CANDIDATES_FILE, load_candidates
from mkc.models.config import load_models_config

FOLDER = CANDIDATES_FILE.parent
CONFIRM = FOLDER / "candidates-confirm.yaml"
OPENROUTER = FOLDER / "candidates-openrouter.yaml"
ROLES = ("extract_vision", "infer_lbs")


def test_it_names_exactly_the_production_models() -> None:
    """The file records step 0's confirm run (decision 302's models). Decision 339 moved
    `infer_lbs` to Grok 4.5 after that run, so only `extract_vision` still matches production."""
    roles = load_models_config().roles
    found = load_candidates(CONFIRM)
    assert set(found.roles) == set(ROLES)
    extract = roles["extract_vision"]
    assert {c.id for c in found.roles["extract_vision"]} == {f"{extract.provider}:{extract.model}"}
    assert roles["infer_lbs"].model == "x-ai/grok-4.5"


def test_they_are_luna_and_sol() -> None:
    found = load_candidates(CONFIRM)
    assert [c.id for c in found.roles["extract_vision"]] == ["openrouter:openai/gpt-6-luna"]
    assert [c.id for c in found.roles["infer_lbs"]] == ["openrouter:openai/gpt-6-sol"]


def test_split_keys_and_prices_follow_the_openrouter_file() -> None:
    confirm = load_candidates(CONFIRM)
    full = load_candidates(OPENROUTER)
    assert (confirm.split, list(confirm.keys)) == (full.split, list(full.keys))
    for role, cands in confirm.roles.items():
        prices = {c.id: c.price for c in full.roles[role]}
        for c in cands:
            assert c.price is not None and c.price.source, c.id
            assert c.price == prices[c.id], c.id
