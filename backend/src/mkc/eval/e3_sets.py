"""The E3 scenario sets and their check (MKC-39, feature 56, design 11.4, decision 146).

One YAML file per operator in the repo's `eval/e3/` (`<operator>.yaml`), synthetic sites only.
A scenario holds the site as a German `text` (for the live run's fact extraction and the
user's blind subset, MKC-365) and as `facts` (the `SiteFacts` the replay run advises on), and
the `expected` answer: the concept number as the operator prints it (or null when no
confirmed concept is expected), its LBS code with its provenance, and the fact keys the
advisor should ask.

`source` says where the expected answer comes from: `derived` (it follows from the approved
records or verified gold named in `derived_from`) or `drafted` (written by hand or a model).
A drafted answer gets a second model's `check` in MKC-365; the user verifies only the
disagreements (`disagreements`) and a blind subset, and their answer goes into `verified`,
which wins (`truth`).

`check_set` lists structural problems, each naming the scenario id or the split; a set the
second model and the user have not seen yet is still a sound one.
"""

from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from mkc.advisor.facts import FACT_KEYS, SiteFacts
from mkc.eval.paths import eval_path
from mkc.reference.lbs import is_valid_code

OPERATORS = ("stromnetz-berlin", "sachsennetze", "new-netz")
"""Every operator of `operators.yaml` (MKC-535, decision 262). An operator without a set file
in `eval/e3/` has no set yet: NEW Netz's comes with MKC-365."""
SETS_DIR = eval_path("e3")  # MKC-626: MKC_EVAL_DIR, in the image too

_STRICT = ConfigDict(frozen=True, extra="forbid")
_NOT_SCENARIO_FACTS = ("operator_id", "out_of_scope", "flagged", "unchecked")
"""`SiteFacts` fields a scenario never sets: the operator is the set's, the rest is what the
advisor's guards write."""


class Expected(BaseModel):
    """An answer: the expected one, the second model's (`check`) or the user's (`verified`)."""

    model_config = _STRICT

    concept: str | None = None
    lbs: str | None = None
    lbs_provenance: Literal["stated", "inferred"] | None = None
    questions: tuple[str, ...] = ()


class Scenario(BaseModel):
    model_config = _STRICT

    id: str = Field(min_length=1)
    split: str
    text: str
    facts: SiteFacts
    expected: Expected
    source: Literal["derived", "drafted"]
    derived_from: list[str] = Field(default_factory=list)
    check: Expected | None = None
    verified: Expected | None = None

    @property
    def truth(self) -> Expected:
        """The user's answer when there is one, else the expected one."""
        return self.verified if self.verified is not None else self.expected


class ScenarioSet(BaseModel):
    model_config = _STRICT

    name: Literal["e3"] = Field(alias="set")
    operator: str = Field(min_length=1)
    scenarios: list[Scenario]


def _unknown_keys(given: Any, known: Any, path: str) -> list[str]:
    """The keys of `given` that the validated facts (`known`) do not have: `SiteFacts`
    ignores an unknown key, so a typo would silently describe another site."""
    if isinstance(given, Mapping) and isinstance(known, Mapping):
        found = [f"{path}{key}" for key in given if key not in known]
        for key, value in given.items():
            if key in known:
                found += _unknown_keys(value, known[key], f"{path}{key}.")
        return found
    if isinstance(given, list) and isinstance(known, list):
        return [
            key
            for index, (a, b) in enumerate(zip(given, known, strict=False))
            for key in _unknown_keys(a, b, f"{path}{index}.")
        ]
    return []


def _site_facts(scenario_id: Any, facts: Any, operator: str) -> SiteFacts:
    if not isinstance(facts, Mapping):
        raise ValueError(f"{scenario_id}: facts must be a mapping")
    reserved = [key for key in _NOT_SCENARIO_FACTS if key in facts]
    if reserved:
        raise ValueError(f"{scenario_id}: facts must not set {', '.join(reserved)}")
    try:
        site = SiteFacts.model_validate({**facts, "operator_id": operator})
    except ValueError as error:
        raise ValueError(f"{scenario_id}: facts are not site facts: {error}") from error
    unknown = _unknown_keys(facts, site.model_dump(), "")
    if unknown:
        raise ValueError(f"{scenario_id}: unknown fact keys {', '.join(unknown)}")
    return site


def load_set(path: Path) -> ScenarioSet:
    """Read one operator's set; a file of the wrong shape, facts that are not `SiteFacts` or
    an unknown fact key is a `ValueError`. Each scenario's facts get the set's operator."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("operator"), str):
        raise ValueError(f"{path}: expected `set:`, `operator:` and `scenarios:`")
    scenarios = data.get("scenarios")
    if not isinstance(scenarios, list) or not all(isinstance(s, dict) for s in scenarios):
        raise ValueError(f"{path}: `scenarios` must be a list of scenarios")
    filled = [
        {**s, "facts": _site_facts(s.get("id"), s.get("facts"), data["operator"])}
        for s in scenarios
    ]
    return ScenarioSet.model_validate({**data, "scenarios": filled})


def _answer_problems(scenario: Scenario, field: str, answer: Expected) -> list[str]:
    where = f"{scenario.id}: {field}"
    problems = []
    if answer.concept is not None and not answer.concept.strip():
        problems.append(f"{where} has an empty concept")
    if answer.concept is not None and answer.lbs is None:
        problems.append(f"{where} names concept {answer.concept} without its LBS code")
    if answer.concept is None and answer.lbs is not None:
        problems.append(f"{where} names LBS code {answer.lbs} without a concept")
    if answer.lbs is not None and not is_valid_code(answer.lbs):
        problems.append(f"{where}: {answer.lbs!r} is not a valid LBS code (check digit)")
    if (answer.lbs is None) != (answer.lbs_provenance is None):
        problems.append(f"{where}: an LBS code and its provenance (lbs_provenance) go together")
    for question in answer.questions:
        if question not in FACT_KEYS:
            problems.append(f"{where}: question {question!r} is not a fact key")
        elif question not in scenario.facts.unknown:
            problems.append(
                f"{where}: question {question!r} is not in facts.unknown, so it is never asked"
            )
    return problems


def _scenario_problems(scenario: Scenario) -> list[str]:
    problems = []
    if scenario.split not in ("dev", "test"):
        problems.append(f"{scenario.id}: split {scenario.split!r} is not dev or test")
    if not scenario.text.strip():
        problems.append(f"{scenario.id}: empty text")
    if scenario.source == "derived" and not scenario.derived_from:
        problems.append(f"{scenario.id}: a derived answer names what it follows from")
    for field in ("expected", "check", "verified"):
        answer = getattr(scenario, field)
        if answer is not None:
            problems += _answer_problems(scenario, field, answer)
    return problems


def check_set(scenario_set: ScenarioSet) -> list[str]:
    """The set's structural problems, each naming the scenario id or the split; empty when
    sound. The operator is not restricted here."""
    scenarios = scenario_set.scenarios
    problems: list[str] = []
    counts = Counter(s.id for s in scenarios)
    problems += [f"{i}: duplicate id ({n} scenarios)" for i, n in counts.items() if n > 1]
    for scenario in scenarios:
        problems += _scenario_problems(scenario)
    dev = [s for s in scenarios if s.split == "dev"]
    test = [s for s in scenarios if s.split == "test"]
    for scenario in test:
        for other in dev:
            if scenario.text.strip() == other.text.strip():
                problems.append(f"{scenario.id}: same text as dev scenario {other.id}")
            if scenario.facts == other.facts:
                problems.append(f"{scenario.id}: same facts as dev scenario {other.id}")
    if not dev:
        problems.append("dev: the split is empty")
    if not test:
        problems.append("test: the split is empty")
    return problems


def disagreements(scenario_set: ScenarioSet) -> list[Scenario]:
    """The drafted scenarios whose cross-check differs from the expected answer and which the
    user has not verified yet: what the user's form shows (MKC-355, run in MKC-365)."""
    return [
        s
        for s in scenario_set.scenarios
        if s.source == "drafted"
        and s.check is not None
        and s.check != s.expected
        and s.verified is None
    ]
