"""MKC-34 (E6, feature 49): the candidate list kept in the repo (ruling A1).

`eval/e6/candidates.yaml` names the fixed E1/E2 subset (about 5 Berlin concepts of the dev
split) and the candidate models per role: OpenRouter (incl. open-weight Llama 4), Gemini,
Anthropic, the Meta API and Jev Router (`typesafe/jev-router`); never a `-contributor` model.
At least `extract_vision` and `infer_lbs` are compared. Interface: `tests/eval/e6_fixtures.py`.
"""

from pathlib import Path
from typing import Any

import pytest

from mkc.gold.split import GOLD_SPLIT_FILE, load_split
from mkc.models.config import load_models_config
from tests.eval.bench import module
from tests.eval.e6_fixtures import GOOD, candidates_yaml, write_candidates

REPO = Path(__file__).resolve().parents[3]


def committed() -> Any:
    e6 = module("e6")
    assert e6.CANDIDATES_FILE == REPO / "eval" / "e6" / "candidates.yaml"
    assert e6.CANDIDATES_FILE.is_file()
    return e6.load_candidates(e6.CANDIDATES_FILE)


def every_candidate(found: Any) -> list[Any]:
    return [c for cands in found.roles.values() for c in cands]


def test_the_committed_subset_is_about_five_berlin_concepts_of_the_dev_split() -> None:
    found = committed()
    assert found.split == "dev"
    assert 4 <= len(found.keys) <= 6
    assert len(set(found.keys)) == len(found.keys)
    split = load_split(GOLD_SPLIT_FILE)
    for k in found.keys:
        assert k.startswith("stromnetz-berlin:"), k
        assert split.assignments.get(k) == "dev", k


def test_the_committed_roles_include_extraction_and_inference_each_with_a_choice() -> None:
    found = committed()
    assert {"extract_vision", "infer_lbs"} <= set(found.roles)
    for role, cands in found.roles.items():
        assert len(cands) >= 2, role
        assert len({c.id for c in cands}) == len(cands), role


def test_the_committed_candidates_span_the_named_providers() -> None:
    cands = every_candidate(committed())
    ids = {c.id for c in cands}
    assert any(c.provider == "openrouter" and c.model.startswith("deepseek/") for c in cands), ids
    assert any(c.provider == "gemini" for c in cands), ids
    # MKC-620 (the user, 09.12.2026): no Claude model (the judge's family), no jev-router.
    assert not any(c.provider == "anthropic" or c.model.startswith("anthropic/") for c in cands)
    assert any(c.provider == "meta" for c in cands), ids
    assert "openrouter:typesafe/jev-router" not in ids


def test_the_committed_candidates_are_priced_and_never_contributor_models() -> None:
    """A model without a price is an error, never cost 0: each candidate carries a price or
    `models.yaml` has one."""
    prices = load_models_config().prices
    for c in every_candidate(committed()):
        assert c.id == f"{c.provider}:{c.model}"
        assert "-contributor" not in c.model, c.id
        assert c.price is not None or c.model in prices.get(c.provider, {}), c.id


def test_the_loader_reads_a_candidate_file(tmp_path: Path) -> None:
    e6 = module("e6")
    found = e6.load_candidates(write_candidates(tmp_path / "c.yaml"))
    assert found.split == "dev"
    assert list(found.roles) == ["extract_vision", "infer_lbs"]
    first = found.roles["extract_vision"][0]
    assert (first.provider, first.model, first.id) == ("openrouter", "x/good-reader", GOOD)
    assert (first.price.input, first.price.output) == (1.0, 2.0)


@pytest.mark.parametrize("model", ["muse-spark-1.3-contributor", "meta/llama-4-contributor"])
def test_the_loader_refuses_a_contributor_model(tmp_path: Path, model: str) -> None:
    e6 = module("e6")
    text = candidates_yaml().replace("m-infer", model)
    with pytest.raises(ValueError, match="contributor"):
        e6.load_candidates(write_candidates(tmp_path / "c.yaml", text))


def test_the_loader_refuses_an_unknown_role(tmp_path: Path) -> None:
    e6 = module("e6")
    text = candidates_yaml(roles={"no_such_role": [GOOD]})
    with pytest.raises(ValueError):
        e6.load_candidates(write_candidates(tmp_path / "c.yaml", text))


VERIFIED_DEV = [  # verified by the user on 30.11.2026 (MKC-631, decision 297)
    "stromnetz-berlin:1.2",
    "stromnetz-berlin:2.1",
    "stromnetz-berlin:3.2",
    "stromnetz-berlin:4",
    "stromnetz-berlin:5",
    "stromnetz-berlin:11.1",
]


def test_e6_runs_on_the_dev_concepts_with_verified_gold() -> None:
    """MKC-631: the five MKC-25 pinned keys were never labelled; E6 runs on the six dev
    concepts the user verified, or E6 would exit 2 for a key without verified gold."""
    assert list(committed().keys) == VERIFIED_DEV
