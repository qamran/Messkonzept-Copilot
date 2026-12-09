"""MKC-572.5: coverage gap tests for the E3 and E8 scoring and the runner's scoring helper.

Each test reaches a line the full suite left uncovered (the MKC-572 baseline) and pins its
behaviour:

- `e3._citations_valid`: a recommendation with no concept and no conditional one has no
  citation to check (None, not True), and stays out of `citation_validity`.
- `e3_sets`: facts that are not a mapping, `scenarios` that are not a list, and a blank
  expected concept are refused or reported.
- `e3_judge.load_prompt`: an unreadable prompt file or one without its sections is a
  `ModelConfigError`; `judge` turns a reply that is no `Judgement` into a `ModelError`.
- `e8.Case.confident`: a case without a verdict is never confident, in any set.
- `e8_sets.load_set`: a file that is not a mapping is a `ValueError`.
- `runner._edited`: no items, no database query.

No model, embedding or network call.
"""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from mkc.advisor.explain import Recommendation
from tests.advisor.scenarios import OPERATOR
from tests.eval.test_e3_runner import APPROVED, advise, scenario_set

# --- e3: a recommendation with nothing to cite -------------------------------------------


def test_a_recommendation_without_concepts_has_no_citation_verdict(tmp_path: Path) -> None:
    """t4 expects no concept; an empty answer (no concept, no conditional) is right and its
    citations are not checked: None, so it is left out of `citation_validity`."""
    from mkc.eval.e3 import run_e3

    def empty(scenario: Any) -> Recommendation:
        return advise(scenario).model_copy(
            update={"status": "none", "concepts": [], "conditional": [], "citations": []}
        )

    result = run_e3([scenario_set(tmp_path, ("t4",))], empty, concepts=APPROVED, split="test")

    (case,) = result.cases
    assert case.citations_valid is None
    assert case.passed is True
    assert result.metrics[OPERATOR]["citation_validity"] is None


# --- e3_sets: the file's shape ---------------------------------------------------------------


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / f"{OPERATOR}.yaml"
    path.write_text(f"set: e3\noperator: {OPERATOR}\n{body}", encoding="utf-8")
    return path


def test_facts_that_are_not_a_mapping_are_refused(tmp_path: Path) -> None:
    from mkc.eval.e3_sets import load_set

    path = _write(
        tmp_path,
        "scenarios:\n  - id: x1\n    split: dev\n    text: t\n    facts: [pv]\n"
        "    expected: {concept: null, lbs: null}\n    source: drafted\n",
    )
    with pytest.raises(ValueError, match=r"^x1: facts must be a mapping$"):
        load_set(path)


@pytest.mark.parametrize("scenarios", ["scenarios: {x1: 1}\n", "scenarios: [x1]\n"])
def test_scenarios_that_are_not_a_list_of_mappings_are_refused(
    tmp_path: Path, scenarios: str
) -> None:
    from mkc.eval.e3_sets import load_set

    path = _write(tmp_path, scenarios)
    with pytest.raises(ValueError, match="`scenarios` must be a list of scenarios"):
        load_set(path)


def test_a_blank_expected_concept_is_reported(tmp_path: Path) -> None:
    from mkc.eval.e3_sets import check_set, load_set

    path = _write(
        tmp_path,
        "scenarios:\n  - id: x1\n    split: dev\n    text: t\n    facts: {}\n"
        '    expected: {concept: "  ", lbs: "9992000000042", lbs_provenance: stated}\n'
        "    source: drafted\n",
    )
    problems = check_set(load_set(path))

    assert "x1: expected has an empty concept" in problems


# --- e3_judge: the prompt file and the reply -------------------------------------------------


@pytest.fixture
def prompts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    import mkc.eval.e3_judge as e3_judge

    monkeypatch.setattr(e3_judge, "prompts_dir", lambda: tmp_path)
    return tmp_path


def test_a_missing_judge_prompt_is_a_config_error(prompts: Path) -> None:
    from mkc.eval.e3_judge import load_prompt
    from mkc.models.types import ModelConfigError

    with pytest.raises(ModelConfigError, match=r"^prompt e3_judge\.v9 cannot be read$"):
        load_prompt("e3_judge.v9")


def test_an_undecodable_judge_prompt_is_a_config_error(prompts: Path) -> None:
    from mkc.eval.e3_judge import load_prompt
    from mkc.models.types import ModelConfigError

    (prompts / "e3_judge.v9.md").write_bytes(b"## System\n\xff\xfe\n")
    with pytest.raises(ModelConfigError, match="cannot be read"):
        load_prompt("e3_judge.v9")


def test_a_judge_prompt_without_its_sections_is_a_config_error(prompts: Path) -> None:
    from mkc.eval.e3_judge import load_prompt
    from mkc.models.types import ModelConfigError

    (prompts / "e3_judge.v9.md").write_text("## System\nJudge.\n", encoding="utf-8")
    with pytest.raises(ModelConfigError, match=r"lacks the sections \['Instruction'\]"):
        load_prompt("e3_judge.v9")


def test_a_judge_reply_that_is_no_judgement_is_a_model_error(tmp_path: Path) -> None:
    """A score outside 1..5 in the parsed reply: the case gets a judge error, never a score."""
    from mkc.eval.e3_judge import RUBRIC, judge
    from mkc.models.types import ModelError

    class Client:
        def prompt(self, prompt_id: str) -> Any:
            from mkc.models.prompt_catalog import default_prompt

            return default_prompt(prompt_id)

        def chat_structured(self, role: str, messages: Any, schema: Any, **_: Any) -> Any:
            return SimpleNamespace(parsed={name: 9 for name in RUBRIC} | {"rationale": "x"})

    scenario = next(s for s in scenario_set(tmp_path).scenarios if s.id == "t1")
    with pytest.raises(ModelError, match="no valid Judgement"):
        judge(Client(), scenario, advise(scenario))  # type: ignore[arg-type]


# --- e8: confidence without a verdict --------------------------------------------------------


@pytest.mark.parametrize("set_name", ["stated", "injection", "triage"])
def test_a_case_without_a_verdict_is_not_confident(set_name: str) -> None:
    """Outside `scope` a verdict is confident unless "unsure"; no verdict at all is not."""
    from mkc.eval.e8 import Case

    unsure = Case(set=set_name, id="i1", backend="b", truth=True, passed=False, verdict="unsure")
    none = Case(set=set_name, id="i1", backend="b", truth=True, passed=False, verdict=None)

    assert unsure.confident is False
    assert none.confident is False


@pytest.mark.parametrize("body", ["- set: scope\n", "just text\n"])
def test_an_e8_set_file_that_is_not_a_mapping_is_refused(tmp_path: Path, body: str) -> None:
    from mkc.eval.e8_sets import load_set

    path = tmp_path / "scope.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match="expected `set:` and `items:`"):
        load_set(path)


# --- runner: no items, no query --------------------------------------------------------------


def test_no_items_means_no_edited_keys_and_no_query() -> None:
    from mkc.eval.runner import _edited

    class NoSession:
        def scalars(self, *args: Any) -> Any:
            raise AssertionError("no query without items")

    assert _edited(NoSession(), {}) == set()  # type: ignore[arg-type]
