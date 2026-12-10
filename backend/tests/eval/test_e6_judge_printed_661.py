"""MKC-661 part A (issue #661; prompt critique of 10.12.2026, P1 part A): the E6 judge
report says per LBS code whether the gold prints it, as a fact beside the judge's verdict.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-j.md`):

- **`printed`:** every item of `concepts[].grades[<model>]` of a judged `infer_lbs` concept
  carries `printed: bool`, True when the code is in `e1.stated_codes(gold[key])`. `_report`
  sets it, so `run_judge` (a fresh pass) and `merge_judges` (the `e6-rescore --judge-report`
  rebuild, no model call) both give it. The judge's own fields (`code`, `verdict`, `as_fact`,
  `reason`) are not changed; extraction items get no `printed`. The judge never sees it.
- **Calibration:** `agreement(form, judge_report)` keeps its signature and its fields
  (`status`, `labelled`, `agreed`, `share`: the judge's agreement with the labels) and adds
  `printed_agreed` and `printed_share`: the agreement of the user's rule, read from the
  items' `printed` (printed -> `follows`, not printed -> `unsupported`; a `weak` label never
  matches the rule), over the same compared items.

The committed files: `eval/reports/10122026174514-e6-judge.json`, `eval/reports/
10122026174514-e6.json` and the labelled form `eval/e6/calibration/10122026174514-form.yaml`.
The dev gold is not committed, so `STATED` holds the stated codes of the six dev keys,
copied from the verified dev gold export of 10.12.2026 (codes only, facts of the public
Berlin PDF); the rebuild of the committed report must give the committed report's
`infer_lbs` disagreements, which ties `STATED` to committed evidence.
"""

import copy
import json
from pathlib import Path
from typing import Any

import yaml

from mkc.eval import e6_judge
from tests.eval.e6_fixtures import gold
from tests.eval.test_e6_judge_pass import Judge, judged
from tests.models.fakes import ai

ROOT = Path(__file__).resolve().parents[3]
JUDGE_REPORT = ROOT / "eval" / "reports" / "10122026174514-e6-judge.json"
E6_REPORT = ROOT / "eval" / "reports" / "10122026174514-e6.json"
FORM = ROOT / "eval" / "e6" / "calibration" / "10122026174514-form.yaml"

STATED: dict[str, set[str]] = {
    "stromnetz-berlin:1.2": {"9992000000034"},
    "stromnetz-berlin:11.1": {"9992000000133", "9992000000042"},
    "stromnetz-berlin:2.1": {"9992000000042"},
    "stromnetz-berlin:3.2": {"9992000000133"},
    "stromnetz-berlin:4": {"9992000000167", "9992000000159"},
    "stromnetz-berlin:5": {"9992000000084", "9992000000133"},
}


def _gold() -> dict[str, dict[str, Any]]:
    return {
        k: {"lbs": [{"code": c, "provenance": "stated"} for c in sorted(v)]}
        for k, v in STATED.items()
    }


def _load(path: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def _rebuilt() -> tuple[dict[str, Any], dict[str, Any]]:
    """(the committed judge report, its rebuild against the committed E6 report)."""
    committed = _load(JUDGE_REPORT)
    rebuilt = e6_judge.merge_judges(
        [copy.deepcopy(committed)], _load(E6_REPORT), _gold(), sources=[JUDGE_REPORT.name]
    )
    lbs = [d for d in rebuilt["disagreements"] if d["role"] == "infer_lbs"]
    assert lbs == [d for d in committed["disagreements"] if d["role"] == "infer_lbs"], (
        "STATED does not reproduce the committed report's LBS disagreements"
    )
    return committed, rebuilt


def _lbs_items(report: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [
        (c["key"], item)
        for c in report["concepts"]
        if c["role"] == "infer_lbs" and c["status"] == "judged"
        for items in c["grades"].values()
        for item in items
    ]


def test_the_rebuilt_report_marks_each_lbs_code_printed_or_not() -> None:
    _, rebuilt = _rebuilt()
    items = _lbs_items(rebuilt)
    assert len(items) == 132
    for key, item in items:
        assert "printed" in item, f"{key} {item['code']}: no printed flag"
        assert item["printed"] is (item["code"] in STATED[key]), (key, item["code"])
    assert sum(1 for _, i in items if i["printed"]) == 42
    for concept in rebuilt["concepts"]:
        if concept["role"] == "extract_vision":
            for grades in concept["grades"].values():
                assert all("printed" not in g for g in grades), "printed is for LBS codes only"


def test_printed_sits_beside_the_verdict_and_changes_no_grade() -> None:
    committed, rebuilt = _rebuilt()
    assert any("printed" in i for _, i in _lbs_items(rebuilt))
    stripped = copy.deepcopy(rebuilt["concepts"])
    for concept in stripped:
        for grades in concept["grades"].values():
            for item in grades:
                item.pop("printed", None)
    assert stripped == committed["concepts"]


def test_the_calibration_reports_the_judge_and_the_printed_rule_apart() -> None:
    _, rebuilt = _rebuilt()
    form = yaml.safe_load(FORM.read_text(encoding="utf-8"))
    labelled = [i for i in form["items"] if i.get("verdict")]
    assert len(labelled) == 12
    # The form's own evidence (critique 3.5, checked here): each label is the printed rule.
    for item in labelled:
        rule = "follows" if str(item["code"]) in STATED[item["key"]] else "unsupported"
        assert item["verdict"] == rule, (item["key"], item["code"])

    found = e6_judge.agreement(form, rebuilt)

    assert found["status"] == "labelled"
    assert found["labelled"] == 12
    assert found["agreed"] == 5, "the judge's own agreement stays as committed"
    assert found["share"] == 5 / 12
    assert found["printed_agreed"] == 12
    assert found["printed_share"] == 1.0


def _report(printed: bool, verdict: str) -> dict[str, Any]:
    item = {"code": "9992000000133", "verdict": verdict, "as_fact": False, "reason": ""}
    return {
        "concepts": [
            {
                "role": "infer_lbs",
                "key": "k:1",
                "status": "judged",
                "systems": {"A": "m:x"},
                "grades": {"m:x": [{**item, "printed": printed}]},
            }
        ]
    }


def _form(label: str) -> dict[str, Any]:
    return {"items": [{"id": e6_judge._item_id("k:1", "m:x", "9992000000133"),
                       "key": "k:1", "code": "9992000000133", "verdict": label}]}  # fmt: skip


def test_the_printed_rule_maps_printed_to_follows_and_else_unsupported() -> None:
    cases = [
        (True, "follows", 1),
        (True, "unsupported", 0),
        (False, "unsupported", 1),
        (False, "follows", 0),
        (True, "weak", 0),
        (False, "weak", 0),
    ]
    for printed, label, agreed in cases:
        found = e6_judge.agreement(_form(label), _report(printed, "weak"))
        assert found["printed_agreed"] == agreed, (printed, label)
        assert found["printed_share"] == float(agreed), (printed, label)
        assert found["agreed"] == int(label == "weak"), "the judge's count is its own"


def test_a_fresh_judge_pass_marks_printed(tmp_path: Path) -> None:
    from mkc.eval import e1

    report = judged(tmp_path, Judge(responses=[ai("unused")]))
    items = _lbs_items(report)
    assert items
    for key, item in items:
        assert item["printed"] is (item["code"] in e1.stated_codes(gold()[key])), key
