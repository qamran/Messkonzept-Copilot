"""MKC-641: one E6 report and one E6 judge report from the day's runs.

The eval report page shows the latest report of each suite, so the production E6 runs of
10.12.2026 (one Job per provider, then reruns of single candidates after decision 299) are
merged into one E6 report and one judge report, with no model call:

- `merge_reports`: a candidate in two runs becomes one case whose drafts are the union
  (refused when both drafted the same key); calls and cost add up; the notes name every source.
- `rescore` refuses a report whose drafted keys do not match its `set_sizes.keys`.
- `merge_judges`: the judge reports' per-concept entries, rebuilt into rows against the merged
  E6 report; an entry not judged (`no_source`, `max_eur`) is dropped when another entry judged
  every one of its models for the same role and key.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from mkc.eval.e6 import merge_reports, rescore
from mkc.eval.e6_judge import merge_judges
from tests.eval.test_e6_scores import GOLD

runner = CliRunner()

A, B, C = "stromnetz-berlin:1.2", "stromnetz-berlin:2.1", "stromnetz-berlin:3.2"
GEM, LUNA = "openrouter:google/gemini-3.8-flash", "openrouter:openai/gpt-6-luna"
JUDGE = {"model": "anthropic:claude-fable-5-2", "effort": "medium", "max_output_tokens": 12000}


def _case(model: str, keys: list[str], *, calls: int, cost: str, latency: int) -> dict[str, Any]:
    return {
        "key": f"extract_vision:{model}",
        "role": "extract_vision",
        "model": model,
        "status": "ran",
        "accuracy": {"exact_match": 0.0},
        "calls": calls,
        "cost_eur": cost,
        "latency_ms": latency,
        "outputs": {k: copy.deepcopy(GOLD) for k in keys},
    }


def _e6(
    cases: list[dict[str, Any]], keys: int, *, spend: str, split: str = "dev"
) -> dict[str, Any]:
    return {
        "suite": "e6",
        "split": split,
        "models": [c["model"] for c in cases],
        "prompt_versions": ["extract_system.v1"],
        "model_mode": "live",
        "spend_eur": spend,
        "set_sizes": {"keys": keys, "e2_cases": keys, "candidates": len(cases)},
        "max_eur": 1.0,
        "not_run": [],
        "notes": ["E6 note"],
        "cases": cases,
    }


def _day() -> tuple[dict[str, Any], dict[str, Any]]:
    """Job B: Gemini drafted A only, Luna A, B and C; the rerun: Gemini on B and C."""
    job = _e6(
        [
            _case(GEM, [A], calls=10, cost="0.100000", latency=100),
            _case(LUNA, [A, B, C], calls=30, cost="0.300000", latency=200),
        ],
        3,
        spend="0.400000",
    )
    rerun = _e6([_case(GEM, [B, C], calls=20, cost="0.200000", latency=400)], 2, spend="0.200000")
    return job, rerun


def test_a_candidate_in_two_runs_becomes_one_case() -> None:
    job, rerun = _day()
    merged = merge_reports([job, rerun], sources=["job.json", "rerun.json"])
    assert [c["key"] for c in merged["cases"]] == [
        f"extract_vision:{GEM}",
        f"extract_vision:{LUNA}",
    ]
    gem = merged["cases"][0]
    assert sorted(gem["outputs"]) == [A, B, C]
    assert gem["calls"] == 30 and gem["cost_eur"] == "0.300000"
    assert gem["latency_ms"] == 300  # (10 x 100 + 20 x 400) / 30
    assert merged["spend_eur"] == "0.600000"
    assert merged["set_sizes"]["keys"] == 3 and merged["set_sizes"]["candidates"] == 2
    assert any("job.json" in n and "rerun.json" in n for n in merged["notes"])
    assert any(GEM in n for n in merged["notes"])  # the merged case is named


def test_merged_drafts_are_scored_on_every_key() -> None:
    job, rerun = _day()
    merged = merge_reports([job, rerun], sources=["job.json", "rerun.json"])
    scored = rescore(merged, {A: GOLD, B: GOLD, C: GOLD}, source="merged")
    assert scored["cases"][0]["accuracy"]["exact_match"] == 1.0


def test_merge_refuses_two_drafts_of_one_key() -> None:
    job, rerun = _day()
    rerun["cases"][0]["outputs"][A] = copy.deepcopy(GOLD)
    with pytest.raises(ValueError, match=r"1\.2"):
        merge_reports([job, rerun], sources=["job.json", "rerun.json"])


def test_merge_refuses_another_split() -> None:
    job, rerun = _day()
    rerun["split"] = "test"
    with pytest.raises(ValueError, match="split"):
        merge_reports([job, rerun], sources=["job.json", "rerun.json"])


def test_rescore_refuses_drafted_keys_short_of_the_set_size() -> None:
    """A single-candidate report that failed a key would otherwise score on fewer keys."""
    job, _ = _day()
    job["cases"] = [job["cases"][0]]  # Gemini drafted A only; the run had 3 keys
    with pytest.raises(ValueError, match="keys"):
        rescore(job, {A: GOLD, B: GOLD, C: GOLD}, source="job.json")


def _grades(n: int, grade: str = "correct") -> list[dict[str, Any]]:
    return [{"field": f"f{i}", "grade": grade, "reason": None} for i in range(n)]


def _judge(concepts: list[dict[str, Any]], spend: str) -> dict[str, Any]:
    return {
        "suite": "e6-judge",
        "split": "dev",
        "models": [JUDGE["model"]],
        "judge": dict(JUDGE),
        "prompt_versions": ["e6_judge.v1"],
        "spend_eur": spend,
        "max_eur": 1.0,
        "concepts": concepts,
        "cases": [],
        "rows": [],
        "notes": ["judge note"],
    }


def _entry(key: str, models: list[str], status: str, grades: dict[str, Any]) -> dict[str, Any]:
    systems = {chr(65 + i): m for i, m in enumerate(models)}
    return {
        "role": "extract_vision",
        "key": key,
        "systems": systems,
        "grades": grades,
        "status": status,
    }


def _judges() -> list[dict[str, Any]]:
    first = _judge(
        [
            _entry(A, [GEM, LUNA], "judged", {GEM: _grades(10), LUNA: _grades(10)}),
            _entry(B, [LUNA], "judged", {LUNA: _grades(10)}),
            _entry(C, [LUNA], "judged", {LUNA: _grades(10)}),
        ],
        "0.500000",
    )
    # a pass with no source page, then one that judged Gemini's rerun concepts
    blind = _judge([_entry(B, [GEM], "no_source", {}), _entry(C, [GEM], "no_source", {})], "0")
    second = _judge(
        [
            _entry(B, [GEM], "judged", {GEM: _grades(10)}),
            _entry(C, [GEM], "judged", {GEM: _grades(5) + _grades(5, "partly")}),
        ],
        "0.200000",
    )
    return [first, blind, second]


def test_merged_judge_rows_cover_every_judged_concept() -> None:
    job, rerun = _day()
    merged = rescore(
        merge_reports([job, rerun], sources=["j", "r"]), {A: GOLD, B: GOLD, C: GOLD}, source="m"
    )
    report = merge_judges(_judges(), merged, {A: GOLD, B: GOLD, C: GOLD}, sources=["x", "y", "z"])
    rows = {r["model"]: r for r in report["rows"]}
    assert rows[GEM]["status"] == "judged"  # the no_source entries were superseded
    assert rows[GEM]["judge"]["grades"]["correct"] == 25
    assert rows[GEM]["judge"]["share_correct"] == 25 / 30
    assert rows[GEM]["concepts"] == 3
    assert rows[LUNA]["judge"]["share_correct"] == 1.0
    assert rows[GEM]["gold"]["exact_match"] == 1.0  # the merged E6 report's scores
    assert report["spend_eur"] == "0.700000"
    assert len(report["concepts"]) == 5
    assert report["calibration"] == {"status": "pending", "labelled": 0}
    assert any("x" in n and "z" in n for n in report["notes"])


def test_merge_judges_refuses_another_judge() -> None:
    job, rerun = _day()
    merged = merge_reports([job, rerun], sources=["j", "r"])
    judges = _judges()
    judges[2]["judge"] = {**JUDGE, "effort": "high"}
    with pytest.raises(ValueError, match="judge"):
        merge_judges(judges, merged, {A: GOLD, B: GOLD, C: GOLD}, sources=["x", "y", "z"])


def test_e6_rescore_merges_reports_and_judges(tmp_path: Path) -> None:
    job, rerun = _day()
    paths = []
    for name, data in (("job-e6.json", job), ("rerun-e6.json", rerun)):
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
        paths += ["--report", str(tmp_path / name)]
    for i, data in enumerate(_judges()):
        (tmp_path / f"j{i}.json").write_text(json.dumps(data), encoding="utf-8")
        paths += ["--judge-report", str(tmp_path / f"j{i}.json")]
    items = [{"key": k, "split": "dev", "payload": GOLD} for k in (A, B, C)]
    (tmp_path / "gold.json").write_text(json.dumps({"items": items}), encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        [
            "eval",
            "e6-rescore",
            *paths,
            "--gold-file",
            str(tmp_path / "gold.json"),
            "--out",
            str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    (e6_json,) = out.glob("*-e6.json")
    (judge_json,) = out.glob("*-e6-judge.json")
    assert len(json.loads(e6_json.read_text(encoding="utf-8"))["cases"]) == 2
    rows = json.loads(judge_json.read_text(encoding="utf-8"))["rows"]
    assert {r["model"] for r in rows} == {GEM, LUNA}
