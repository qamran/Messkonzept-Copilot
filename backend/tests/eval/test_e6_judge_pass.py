"""MKC-620.3 and 620.4: the E6 judge pass and its report (the user's choices, 09.12.2026).

The pass reads one or more E6 reports (one per provider's run) and makes **one blind call per
concept and role**: every candidate's output on that concept, named A, B, ... in an order
shuffled by a seed taken from the concept key and role (so record and replay meet the same
request), with no model names and no gold.

- Extraction calls also carry the concept's source text; LBS calls the masked facts.
- `max_eur`: before each call, the spend so far plus its bound (its input bytes as tokens at
  the input price, plus the role's output limit at the output price) must stay within the
  cap, or the call is not made and its rows say `max_eur`.
- A failed call (a `ModelError`) marks that concept `judge_error`; the others go on. A setup
  error (`ModelConfigError`) ends the pass.
- A candidate of the judge's family is refused before any call.
- The report: per role and model, the gold score from the E6 report beside the judge's
  summary; per concept, the grades with reasons and the A/B map; the judge's spend, prompt
  version and effort; and the cases where judge and gold disagree.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import Field

from mkc.models.client import ModelClient
from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
from mkc.models.types import TransientModelError
from tests.eval.e6_fixtures import BAD, GOOD, INFER_A, INFER_B, Fleet, gold
from tests.eval.test_e6_runner import run
from tests.models.fakes import FakeChatModel, ai

TAG = re.compile(r"<(\w+)>(.*?)</\1>", re.S)


class Judge(FakeChatModel):
    """A fake Fable: it takes the role's options, reads the blind packet and grades every
    field `correct` and every code `follows`; `fail_on` makes the call fail for a concept
    whose data holds that text."""

    output_config: dict[str, Any] | None = None
    max_tokens: int | None = None
    tool: dict[str, Any] | None = None
    fail_on: str = ""
    packets: list[dict[str, Any]] = Field(default_factory=list)

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        self.tool = convert_to_openai_tool(tools[0])["function"]
        return super().bind_tools(tools, **kwargs)

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        user = str(messages[-1].content)
        if self.fail_on and self.fail_on in user:
            raise TransientModelError("judge down")
        tags = {name: body for name, body in TAG.findall(user)}
        outputs = json.loads(tags["outputs"])
        self.packets.append({"task": tags["task"], "outputs": outputs, "text": user})
        assert self.tool is not None
        systems: list[dict[str, Any]] = []
        for name, out in outputs.items():
            if "extraction" in tags["task"]:
                fields = [{"field": f, "grade": "correct", "reason": ""} for f in out]
                systems.append({"system": name, "fields": fields})
            else:
                codes = [
                    {"code": c["code"], "verdict": "follows", "as_fact": False, "reason": ""}
                    for c in out
                ]
                systems.append({"system": name, "codes": codes})
        call = {"id": "j", "name": self.tool["name"], "args": {"systems": systems}}
        return ChatResult(generations=[ChatGeneration(message=ai("", tool_calls=[call]))])


def judge_client(judge: Judge) -> ModelClient:
    return ModelClient(load_models_config(DEFAULT_MODELS_FILE), lambda p, m, t: judge)


def reports(tmp_path: Path) -> list[dict[str, Any]]:
    """The E6 report of the fakes, without INFER_A (an `anthropic:` model, the judge's
    family), split into two reports as the per-provider runs give them."""
    report = run(tmp_path, Fleet())
    cases = [c for c in report["cases"] if c["model"] != INFER_A]
    first = {**report, "cases": [c for c in cases if c["role"] == "extract_vision"]}
    second = {**report, "cases": [c for c in cases if c["role"] == "infer_lbs"]}
    return [first, second]


def source(key: str) -> str:
    return f"Quelltext von {key}"


def judged(tmp_path: Path, judge: Judge, **kwargs: Any) -> dict[str, Any]:
    from mkc.eval import e6_judge

    kwargs.setdefault("max_eur", 5.0)
    return e6_judge.run_judge(
        reports(tmp_path), judge_client(judge), sources=source, gold=gold(), **kwargs
    )


def test_one_blind_call_per_concept_and_role(tmp_path: Path) -> None:
    judge = Judge(responses=[ai("unused")])
    report = judged(tmp_path, judge)
    extraction = [p for p in judge.packets if "extraction" in p["task"]]
    lbs = [p for p in judge.packets if "lbs" in p["task"]]
    assert len(extraction) == len(gold())  # one per gold key, both models in it
    assert all(sorted(p["outputs"]) == ["A", "B"] for p in extraction)
    assert lbs and all(sorted(p["outputs"]) == ["A"] for p in lbs)  # INFER_B only
    for packet in judge.packets:
        for name in (GOOD, BAD, INFER_B, "good-reader", "bad-reader", "m-infer"):
            assert name not in packet["text"], "no model name reaches the judge"
    assert all("Quelltext von" in p["text"] for p in extraction)
    assert report["judge"]["model"] == "anthropic:claude-fable-5-2"
    assert report["judge"]["effort"] == "medium"
    assert report["prompt_versions"] == ["e6_judge.v2"]  # MKC-661


def test_the_shuffle_is_seeded_by_the_concept(tmp_path: Path) -> None:
    first = judged(tmp_path, Judge(responses=[ai("unused")]))
    (tmp_path / "again").mkdir()
    second = judged(tmp_path / "again", Judge(responses=[ai("unused")]))
    maps = [{(c["role"], c["key"]): c["systems"] for c in r["concepts"]} for r in (first, second)]
    assert maps[0] == maps[1]
    orders = {tuple(m.values()) for k, m in maps[0].items() if k[0] == "extract_vision"}
    assert len(orders) == 2, "the order differs between concepts (both orders occur)"


def test_rows_carry_gold_beside_the_judge(tmp_path: Path) -> None:
    report = judged(tmp_path, Judge(responses=[ai("unused")]))
    rows = {(r["role"], r["model"]): r for r in report["rows"]}
    assert rows[("extract_vision", GOOD)]["gold"]["exact_match"] == 1.0  # MKC-641 adds scores
    assert rows[("extract_vision", GOOD)]["judge"]["grades"]["correct"] > 0
    assert rows[("infer_lbs", INFER_B)]["judge"]["verdicts"]["follows"] > 0
    assert all(r["status"] == "judged" for r in rows.values())
    for concept in report["concepts"]:
        assert set(concept["grades"]) == set(concept["systems"].values())


def test_disagreements_are_listed(tmp_path: Path) -> None:
    """The fake grades every BAD draft all `correct`, while gold finds no BAD draft exact:
    each is a disagreement; GOOD's are not."""
    report = judged(tmp_path, Judge(responses=[ai("unused")]))
    found = {(d["role"], d["model"], d["key"]) for d in report["disagreements"]}
    assert {("extract_vision", BAD, k) for k in gold()} <= found
    assert not any(m == GOOD for _, m, _ in found)


def test_a_judge_failure_marks_its_concept_and_the_pass_goes_on(tmp_path: Path) -> None:
    key = sorted(gold())[0]
    report = judged(tmp_path, Judge(responses=[ai("unused")], fail_on=f"Quelltext von {key}"))
    status = {(c["role"], c["key"]): c["status"] for c in report["concepts"]}
    assert status[("extract_vision", key)] == "judge_error"
    assert sum(s == "judged" for s in status.values()) == len(status) - 1


def test_the_cap_stops_calls_before_they_pass_it(tmp_path: Path) -> None:
    judge = Judge(responses=[ai("unused")])
    report = judged(tmp_path, judge, max_eur=0.0001)
    assert judge.packets == []
    assert all(c["status"] == "max_eur" for c in report["concepts"])
    assert float(report["spend_eur"]) == 0.0


def test_a_candidate_of_the_judges_family_is_refused(tmp_path: Path) -> None:
    from mkc.eval import e6_judge

    with pytest.raises(ValueError, match="family"):
        e6_judge.run_judge(
            [run(tmp_path, Fleet())], judge_client(Judge(responses=[ai("unused")])),
            sources=source, gold=gold(), max_eur=5.0,
        )  # fmt: skip
