"""MKC-641: E6's extract_vision scores beyond exact match, and `mkc eval e6-rescore`.

Production E6 (10.12.2026): every extract_vision candidate scored E1 exact match 0.0, and
every miss came from `footnotes` alone (free text compared as exact strings). The report keeps
`exact_match` and adds `exact_match_no_footnotes`, `footnotes_f1` and `fields_f1` (micro F1
over the E1 fields). `e6-rescore` recomputes them from a report's stored drafts, with no
model call.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from mkc.eval.e6 import extract_scores, rescore

runner = CliRunner()

GOLD: dict[str, Any] = {
    "title": "Volleinspeisung mit Speicher",
    "number": "1.2",
    "operator": "stromnetz-berlin",
    "source": {"page": 10, "document": "abc"},
    "applications": ["PV-Anlagen", "KWK-Anlagen"],
    "meters": [
        {
            "label": "Z1",
            "types": [],
            "purpose": "Zweirichtung",
            "upstream": None,
            "directions": ["Bezug", "Einspeisung"],
        }
    ],
    "components": [{"kind": "G", "attached_to": "Z1"}, {"kind": "S", "attached_to": "Z1"}],
    "lbs": [{"code": "9992000000034", "condition": None, "rationale": "x", "provenance": "stated"}],
    "formulas": [],
    "footnotes": ["*1) Fussnote eins", "Ein Satz aus dem Text"],
}
KEY_A, KEY_B = "stromnetz-berlin:1.2", "stromnetz-berlin:2.1"


def _draft(**changes: Any) -> dict[str, Any]:
    body = copy.deepcopy(GOLD)
    body.update(changes)
    return body


def test_a_footnote_only_miss_is_exact_without_footnotes() -> None:
    gold = {KEY_A: GOLD}
    scores = extract_scores(gold, {KEY_A: _draft(footnotes=["*1) Fussnote eins"])})
    assert scores["exact_match"] == 0.0
    assert scores["exact_match_no_footnotes"] == 1.0
    # footnotes: 1 of 2 gold found, nothing extra: precision 1, recall 0.5
    assert scores["footnotes_f1"] == pytest.approx(2 / 3)
    assert 2 / 3 < scores["fields_f1"] < 1.0


def test_footnote_f1_ignores_punctuation_and_case() -> None:
    """Production drafts differed from the gold only in list marks and stops ("- a - b"
    against "a; b."); the F1 scores compare letters and digits, casefolded. Exact match
    stays strict."""
    draft = _draft(footnotes=["*1) fussnote - eins.", "Ein Satz aus dem Text"])
    scores = extract_scores({KEY_A: GOLD}, {KEY_A: draft})
    assert scores["exact_match"] == 0.0
    assert scores["footnotes_f1"] == 1.0
    assert scores["fields_f1"] == 1.0


def test_a_missing_draft_misses_every_score() -> None:
    gold = {KEY_A: GOLD, KEY_B: GOLD}
    scores = extract_scores(gold, {KEY_A: _draft()})
    assert scores["exact_match"] == 0.5
    assert scores["exact_match_no_footnotes"] == 0.5
    assert scores["fields_f1"] < 1.0


def test_a_wrong_component_is_no_exact_match_without_footnotes() -> None:
    draft = _draft(components=[{"kind": "G", "attached_to": "Z1"}])
    scores = extract_scores({KEY_A: GOLD}, {KEY_A: draft})
    assert scores["exact_match_no_footnotes"] == 0.0
    assert scores["footnotes_f1"] == 1.0


def _report() -> dict[str, Any]:
    return {
        "suite": "e6",
        "split": "dev",
        "models": ["openrouter:a/x", "openrouter:a/y"],
        "spend_eur": "0.100000",
        "notes": ["a note"],
        "cases": [
            {
                "key": "extract_vision:openrouter:a/x",
                "role": "extract_vision",
                "model": "openrouter:a/x",
                "status": "ran",
                "accuracy": {"exact_match": 0.0},
                "calls": 3,
                "cost_eur": "0.050000",
                "latency_ms": 10,
                "outputs": {KEY_A: _draft(footnotes=[]), KEY_B: _draft()},
            },
            {
                "key": "extract_vision:openrouter:a/y",
                "role": "extract_vision",
                "model": "openrouter:a/y",
                "status": "model_error",
                "accuracy": None,
                "calls": 0,
                "cost_eur": "0.000000",
                "latency_ms": 0,
                "outputs": {},
            },
            {
                "key": "infer_lbs:openrouter:a/x",
                "role": "infer_lbs",
                "model": "openrouter:a/x",
                "status": "ran",
                "accuracy": {"top1": 0.0},
                "calls": 1,
                "cost_eur": "0.01",
                "latency_ms": 5,
                "outputs": {KEY_A: {"facts": {}, "codes": []}},
            },
        ],
    }


def test_rescore_updates_only_extract_accuracy() -> None:
    gold = {KEY_A: GOLD, KEY_B: GOLD}
    before = _report()
    after = rescore(before, gold, source="10122026115824-e6.json")
    ran, failed, infer = after["cases"]
    assert ran["accuracy"]["exact_match"] == 0.5  # KEY_B exact, KEY_A without footnotes
    assert ran["accuracy"]["exact_match_no_footnotes"] == 1.0
    assert failed["accuracy"] is None and failed["status"] == "model_error"
    assert infer["accuracy"] == {"top1": 0.0}
    for field in ("suite", "split", "models", "spend_eur"):
        assert after[field] == before[field]
    assert ran["outputs"] == before["cases"][0]["outputs"]
    assert any("10122026115824-e6.json" in note for note in after["notes"])
    assert before["cases"][0]["accuracy"] == {"exact_match": 0.0}  # the input is not changed


def test_rescore_scores_against_the_keys_the_report_drafted() -> None:
    """A key no candidate drafted is not in the report: the gold is cut to the drafted keys
    of all its cases, so a candidate that failed a key another drafted still misses it."""
    gold = {KEY_A: GOLD, KEY_B: GOLD, "stromnetz-berlin:5": GOLD}
    after = rescore(_report(), gold, source="r.json")
    assert after["cases"][0]["accuracy"]["exact_match"] == 0.5


def test_rescore_refuses_a_report_that_is_not_e6() -> None:
    with pytest.raises(ValueError):
        rescore({"suite": "e1", "cases": []}, {KEY_A: GOLD}, source="x.json")


def test_e6_rescore_writes_a_new_report(tmp_path: Path) -> None:
    report = tmp_path / "10122026115824-e6.json"
    report.write_text(json.dumps(_report()), encoding="utf-8")
    gold_file = tmp_path / "gold.json"
    items = [{"key": k, "split": "dev", "payload": GOLD} for k in (KEY_A, KEY_B)]
    gold_file.write_text(json.dumps({"items": items}), encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        [
            "eval",
            "e6-rescore",
            "--report",
            str(report),
            "--gold-file",
            str(gold_file),
            "--out",
            str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    (written,) = out.glob("*-e6.json")
    data = json.loads(written.read_text(encoding="utf-8"))
    assert data["cases"][0]["accuracy"]["exact_match_no_footnotes"] == 1.0
    assert (out / written.name.replace(".json", ".md")).exists()


def test_an_e6_markdown_has_no_double_blank_line() -> None:
    """An E6 report has no `metrics`; its Markdown says so instead of an empty section that
    leaves two blank lines (markdownlint MD012)."""
    from datetime import datetime

    from mkc.eval.report import markdown

    text = markdown(rescore(_report(), {KEY_A: GOLD, KEY_B: GOLD}, source="r"),
                    now=datetime(2026, 12, 10, 17, 45))  # fmt: skip
    assert "\n\n\n" not in text
