"""MKC-661 part B (issue #661; prompt critique of 10.12.2026, P1 part B): the E6 judge's
prompt `e6_judge.v2` grades the fit of an LBS code, and the judge sees the candidate
structures.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-j.md`):

- `build_messages(role, systems, outputs, context, prompt)` keeps its signature. For
  `infer_lbs` the user message gains a `structures` tag: a JSON list with one entry per code
  that any system names, each exactly `{"code", "bezeichnung", "objects"}` and each object
  with the keys of `mkc.extraction.infer.OBJECT_KEYS`, as `infer.user_text` shows them to
  `infer_lbs`, taken from the Codeliste (`mkc.reference.lbs.load_lbs()`). Still no gold (no
  provenance, nothing printed) and no model names. Extraction requests get no `structures`.
- `PROMPT_VERSION == "e6_judge.v2"`, the file `backend/prompts/e6_judge.v2.md`; `v1` stays
  (the committed reports name it).
- The v2 System part names the `structures` tag (without angle brackets) and holds the
  fit rubric of the critique: "Grade whether the code fits the facts." and "A reason that
  itself says the facts lack what the structure needs is `unsupported`". The v1 `follows`
  line ("the reason follows from the facts and the BDEW rules") is gone.
"""

import json
import re
from pathlib import Path
from typing import Any

from mkc.eval import e6_judge
from mkc.extraction.infer import OBJECT_KEYS
from mkc.models.prompt_catalog import BY_ID, SYSTEM
from mkc.reference.lbs import load_lbs
from tests.eval.test_e6_judge_pass import Judge, judged
from tests.models.fakes import ai

TAG = re.compile(r"<(\w+)>(.*?)</\1>", re.S)
PROMPTS = Path(__file__).resolve().parents[2] / "prompts"
SOL, LUNA = "openrouter:openai/gpt-6-sol", "openrouter:openai/gpt-6-luna"
FACTS = {
    "number": "11.1",
    "meters": [{"label": "Z1", "purpose": "Zweirichtung"}, {"label": "Z2", "purpose": "Erzeugung"}],
}


def _code(code: str, why: str) -> dict[str, Any]:
    return {"code": code, "condition": None, "rationale": why}


def _lbs_request() -> tuple[str, str]:
    """(the system text, the user text) of an LBS request: two systems, one naming a code
    the other does not."""
    systems = {"A": SOL, "B": LUNA}
    outputs = {
        SOL: {"facts": FACTS, "codes": [_code("9992000000133", "Z2 is the generation meter."),
                                        _code("9992000000042", "The draft shows no Z2.")]},
        LUNA: {"facts": FACTS, "codes": [_code("9992000000133", "Cascade with Z2."),
                                         _code("9992000000034", "Only Z1 counts.")]},
    }  # fmt: skip
    prompt = BY_ID["e6_judge"].load()
    messages = e6_judge.build_messages("infer_lbs", systems, outputs, FACTS, prompt)
    return messages[0].content, messages[-1].content


def _expected(codes: set[str]) -> dict[str, dict[str, Any]]:
    return {
        s.code: {
            "code": s.code,
            "bezeichnung": s.bezeichnung,
            "objects": [{k: getattr(o, k) for k in OBJECT_KEYS} for o in s.objects],
        }
        for s in load_lbs()
        if s.code in codes
    }


def test_the_lbs_request_carries_the_candidate_structures() -> None:
    _, user = _lbs_request()
    tags = dict(TAG.findall(user))
    assert "structures" in tags, "no structures tag in the LBS request"
    shown = json.loads(tags["structures"])
    assert isinstance(shown, list)
    by_code = {entry["code"]: entry for entry in shown}
    assert len(by_code) == len(shown), "one entry per code"
    named = {"9992000000133", "9992000000042", "9992000000034"}
    assert by_code == _expected(named)


def test_the_lbs_request_still_holds_no_gold_and_no_model_names() -> None:
    system, user = _lbs_request()
    for text in (system, user):
        for name in (SOL, LUNA, "gpt-6-sol", "gpt-6-luna"):
            assert name not in text
    tags = dict(TAG.findall(user))
    data = " ".join(tags.values())
    assert "provenance" not in data and "stated" not in data and "printed" not in data
    shown = json.loads(tags["structures"])
    assert all(set(entry) == {"code", "bezeichnung", "objects"} for entry in shown)
    assert all(set(o) == set(OBJECT_KEYS) for entry in shown for o in entry["objects"])


def test_an_extraction_request_has_no_structures() -> None:
    prompt = BY_ID["e6_judge"].load()
    messages = e6_judge.build_messages(
        "extract_vision", {"A": SOL}, {SOL: {"number": "1"}}, "Quelltext", prompt
    )
    assert "structures" not in dict(TAG.findall(messages[-1].content))


def test_the_judge_pass_sends_the_structures_and_names_v2(tmp_path: Path) -> None:
    judge = Judge(responses=[ai("unused")])
    report = judged(tmp_path, judge)
    lbs = [p for p in judge.packets if "lbs" in p["task"]]
    assert lbs
    for packet in lbs:
        tags = dict(TAG.findall(packet["text"]))
        assert "structures" in tags
        for out in packet["outputs"].values():
            assert all(set(c) == {"code", "condition", "rationale"} for c in out), "no gold"
        named = {c["code"] for out in packet["outputs"].values() for c in out}
        assert {e["code"] for e in json.loads(tags["structures"])} == named
    assert report["prompt_versions"] == ["e6_judge.v3"]  # MKC-667: v3 keeps v2's LBS task


def test_the_prompt_version_is_v2() -> None:
    """MKC-667 moved the version to `e6_judge.v3` (the extraction rubric; a merged prompt file
    is never changed): v3 keeps this LBS task, and the v2 file stays for its reports."""
    assert e6_judge.PROMPT_VERSION == "e6_judge.v3"
    assert BY_ID["e6_judge"].load().version == "e6_judge.v3"
    assert (PROMPTS / "e6_judge.v2.md").is_file(), "v2 stays: the MKC-661 reports name it"
    assert (PROMPTS / "e6_judge.v1.md").is_file(), "v1 stays: the committed reports name it"


def test_the_v2_rubric_grades_the_fit() -> None:
    system = " ".join(BY_ID["e6_judge"].load().part(SYSTEM).split())
    assert "Grade whether the code fits the facts." in system
    assert (
        "A reason that itself says the facts lack what the structure needs is `unsupported`"
        in system
    )
    assert "`structures`" in system and "<structures>" not in system
    assert "the reason follows from the facts and the BDEW rules" not in system
