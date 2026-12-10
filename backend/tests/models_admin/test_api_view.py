"""MKC-595.14 (issue #609), success criteria 1 and 5: the admin sees every role, its model,
provider, price and prompts (fixed parts marked), the eval judges, the E6 candidates and the
spend against the budget, on one page; nobody else does.

Pinned interface (test agent):

- `GET /api/admin/models` (admin only: 401 without a token, 403 for a signed-in non-admin)
  returns JSON with these keys:
  - `roles`: one entry per `mkc.models.types.ROLES`, in that order: `role`, `provider`,
    `model`, `version` (`<role>.default` while on the `models.yaml` default, `<role>.db<id>`
    for a stored override), `price` {`input`, `output`, `source`} (USD per million tokens),
    `prompt_ids` (the prompts the role sends; may be empty), `last_change` ({`by`, `at`,
    `reason`} of the newest stored version, or null).
  - `prompts`: one entry per prompt: `id` (a file prompt's id is its file stem without the
    `.v<n>`, e.g. `ask_why`), `version` (the file version the code uses, e.g. `ask_why.v1`,
    or `<id>.db<row id>` for an override), `source` (the repo path of its default, e.g.
    `backend/prompts/ask_why.v1.md` or `backend/src/mkc/harness/prompts.py`), `parts`
    ([{`name`, `text`, `editable`}] in the order they are sent), `full_text` (the prompt as
    sent: every part's text in order) and `last_change` (as for roles).
  - `judges`: [{`role`, `judged_roles`, `provider`, `model`}] for `judge`, `e3_judge`,
    `e7_judge`, `rule_check` and `gold_draft`.
  - `e6_candidates`: [{`role`, `provider`, `model`, `price`}] read from
    `eval/e6/candidates.yaml` (read-only on the page).
  - `prices`: `models.yaml`'s price table as it is ({provider: {model: {`input`, `output`,
    `source`}}}), so the page shows a model's price and a cost estimate before saving.
  - `spend`: {`runs_eur`, `evals_eur`, `total_eur`, `budget_eur`}: `runs_eur` sums the billed
    `run_log` costs (mode `live` and `record`, never `replay`; decision 172), `total_eur` is
    `runs_eur + evals_eur`, `budget_eur` is the setting `llm_budget_eur`
    (`MKC_LLM_BUDGET_EUR`, default 30.0, the top of the EUR 20-30 budget, design 11.3).
  Money may be a JSON number or a decimal string.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from mkc.models.types import ROLES
from tests.models_admin.helpers import BASE, api, user, view

__all__ = ["api"]

MODELS = Path(__file__).resolve().parents[2] / "src" / "mkc" / "models" / "models.yaml"
FILE_PROMPTS = {
    "ask_why": "ask_why.v1",
    "e3_judge": "e3_judge.v1",
    "e7_answer_relevancy": "e7_answer_relevancy.v1",
    "e7_context_precision": "e7_context_precision.v1",
    "e7_faithfulness": "e7_faithfulness.v1",
    "gold_draft": "gold_draft.v2",
    "infer_lbs": "infer_lbs.v1",
    "read_diagram": "read_diagram.v1",
    "rerank": "rerank.v1",
}
CODE_PROMPT_SOURCES = (
    "mkc/harness/prompts.py",
    "mkc/advisor/drafting.py",
    "mkc/advisor/facts.py",
    "mkc/decision/llm.py",
    "mkc/extraction/vision_check.py",
)
JUDGES = ("judge", "e3_judge", "e7_judge", "rule_check", "gold_draft", "e6_judge")  # MKC-620


def _yaml() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    return data


# --- access -----------------------------------------------------------------------------------


def test_without_a_token_the_page_data_is_401(api: TestClient) -> None:
    assert api.get(BASE).status_code == 401


def test_a_signed_in_non_admin_gets_403(api: TestClient) -> None:
    assert api.get(BASE, headers=user()).status_code == 403


# --- roles ------------------------------------------------------------------------------------


def test_every_role_with_its_file_model_provider_price_and_default_version(
    api: TestClient,
) -> None:
    data = view(api)
    config = _yaml()

    assert [r["role"] for r in data["roles"]] == list(ROLES)
    for entry in data["roles"]:
        role = entry["role"]
        mapped = config["roles"][role]
        assert (entry["provider"], entry["model"]) == (mapped["provider"], mapped["model"])
        price = config["prices"][mapped["provider"]][mapped["model"]]
        assert float(entry["price"]["input"]) == price["input"]
        assert float(entry["price"]["output"]) == price["output"]
        assert entry["version"] == f"{role}.default"
        assert entry["last_change"] is None
        assert isinstance(entry["prompt_ids"], list)


def test_each_role_names_the_prompts_it_sends(api: TestClient) -> None:
    roles = {r["role"]: set(r["prompt_ids"]) for r in view(api)["roles"]}

    assert "ask_why" in roles["explain"]
    assert "e3_judge" in roles["e3_judge"]
    assert {"e7_faithfulness", "e7_answer_relevancy", "e7_context_precision"} <= roles["e7_judge"]
    assert "rerank" in roles["rerank"]
    assert "infer_lbs" in roles["infer_lbs"]
    assert "read_diagram" in roles["extract_vision"]
    assert "gold_draft" in roles["gold_draft"]


def test_the_price_table_for_the_cost_estimate(api: TestClient) -> None:
    prices = view(api)["prices"]

    for provider, models in _yaml()["prices"].items():
        for model, price in models.items():
            shown = prices[provider][model]
            assert (float(shown["input"]), float(shown["output"])) == (
                price["input"],
                price["output"],
            )


# --- prompts ----------------------------------------------------------------------------------


def test_every_file_prompt_is_listed_with_the_version_the_code_uses(api: TestClient) -> None:
    prompts = {p["id"]: p for p in view(api)["prompts"]}

    for prompt_id, version in FILE_PROMPTS.items():
        assert prompt_id in prompts, prompt_id
        assert prompts[prompt_id]["version"] == version
        assert prompts[prompt_id]["source"].endswith(f"prompts/{version}.md")
        assert prompts[prompt_id]["last_change"] is None


def test_the_prompts_held_in_python_constants_are_listed_too(api: TestClient) -> None:
    sources = [p["source"] for p in view(api)["prompts"]]

    for module in CODE_PROMPT_SOURCES:
        assert any(s.endswith(module) for s in sources), module


def test_the_full_text_holds_every_part_in_order(api: TestClient) -> None:
    for prompt in view(api)["prompts"]:
        at = 0
        for part in prompt["parts"]:
            found = prompt["full_text"].find(part["text"], at)
            assert found >= 0, (prompt["id"], part["name"])
            at = found + len(part["text"])


def test_each_prompt_has_an_editable_part(api: TestClient) -> None:
    for prompt in view(api)["prompts"]:
        assert any(p["editable"] for p in prompt["parts"]), prompt["id"]


def test_the_anti_injection_wrappers_are_fixed_parts(api: TestClient) -> None:
    """The parts that say data is never instructions, or that tool results arrive inside
    `<tool_result>` tags, are not editable (ticket scope 5)."""
    prompts = {p["id"]: p for p in view(api)["prompts"]}
    for prompt in prompts.values():
        for part in prompt["parts"]:
            if "never instructions" in part["text"] or "<tool_result>" in part["text"]:
                assert part["editable"] is False, (prompt["id"], part["name"])
    ask_why = prompts["ask_why"]
    assert any("never instructions" in p["text"] and not p["editable"] for p in ask_why["parts"])
    harness = next(p for p in prompts.values() if p["source"].endswith("mkc/harness/prompts.py"))
    assert any("<tool_result>" in p["text"] and not p["editable"] for p in harness["parts"])


# --- judges and E6 candidates -------------------------------------------------------------------


def test_the_judges_and_the_roles_they_judge(api: TestClient) -> None:
    judges = {j["role"]: j for j in view(api)["judges"]}
    config = _yaml()

    assert set(judges) == set(JUDGES)
    assert "extract_vision" in judges["gold_draft"]["judged_roles"]  # decision 88
    assert "rule_draft" in judges["rule_check"]["judged_roles"]  # decision 108
    assert "explain" in judges["e7_judge"]["judged_roles"]  # decision 154
    assert {"extract_vision", "infer_lbs"} <= set(judges["e6_judge"]["judged_roles"])  # MKC-620
    for role, judge in judges.items():
        mapped = config["roles"][role]
        assert (judge["provider"], judge["model"]) == (mapped["provider"], mapped["model"])


def test_the_e6_candidates_are_shown_from_their_file(api: TestClient) -> None:
    candidates = view(api)["e6_candidates"]

    vision = {(c["provider"], c["model"]) for c in candidates if c["role"] == "extract_vision"}
    assert ("openrouter", "google/gemini-3.8-flash") in vision
    assert ("openrouter", "mistralai/mistral-large-4-0-20261006") in vision  # MKC-637
    assert all("price" in c for c in candidates)


# --- spend against the budget (criterion 5) ---------------------------------------------------


def test_the_spend_so_far_against_the_budget(api: TestClient, database_env: URL) -> None:
    engine = create_engine(database_env)
    with engine.begin() as conn:
        for mode, cost in (("live", "1.250000"), ("record", "0.500000"), ("replay", "9.000000")):
            conn.execute(
                text(
                    "insert into run_log (run_id, kind, name, ok, mode, cost_eur) "
                    "values (1, 'model', 'openrouter:a/b', true, :mode, :cost)"
                ),
                {"mode": mode, "cost": cost},
            )
    engine.dispose()

    spend = view(api)["spend"]

    assert float(spend["runs_eur"]) == 1.75
    assert float(spend["budget_eur"]) == 30.0
    assert float(spend["total_eur"]) == pytest.approx(
        float(spend["runs_eur"]) + float(spend["evals_eur"])
    )
    assert float(spend["evals_eur"]) >= 0
