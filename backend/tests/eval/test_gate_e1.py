"""MKC-35 (CI eval gate), the default suite (ruling H10): E1 over a fixed Berlin test-split
subset, on fakes (no network, no model, no database).

- `eval/gate/subset.yaml` names the subset, keys only: Berlin keys of the test split.
- `mkc.eval.gate_e1.e1_evaluate(keys, *, gold, extract)` returns the gate's `evaluate`: it
  extracts each operator of the keys once with the gate's client, scores the drafts of the
  keys against their gold with E1's scorer, and returns flat metrics and `key`/`passed` cases.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from mkc.eval import gate, gate_e1
from mkc.eval.metrics import FIELDS, FieldScore, Summary
from mkc.gold.split import load_split, natural_order
from tests.extraction.drafts import valid_draft

ROOT = Path(__file__).resolve().parents[3]


# --- the subset file -------------------------------------------------------------------


def test_the_subset_is_berlin_keys_of_the_test_split() -> None:
    keys = gate_e1.load_subset()
    assert keys, "the subset names no key"
    assert len(set(keys)) == len(keys)
    assert keys == sorted(keys, key=natural_order)
    split = load_split()
    for key in keys:
        assert key.startswith("stromnetz-berlin:"), key
        assert split.assignments.get(key) == "test", f"{key} is not on the test side"


def test_the_subset_file_holds_keys_only() -> None:
    import yaml

    data = yaml.safe_load(gate_e1.SUBSET_FILE.read_text(encoding="utf-8"))
    assert set(data) <= {"suite", "split", "keys"}
    assert all(isinstance(k, str) for k in data["keys"])


def test_the_repo_baseline_names_the_suite_and_its_metrics() -> None:
    raw = json.loads(gate.BASELINE_FILE.read_text(encoding="utf-8"))
    assert raw["suite"] == gate_e1.SUITE
    assert raw["subset"] == "eval/gate/subset.yaml"
    names = {"exact_match"} | {f"{f}_{r}" for f in FIELDS for r in ("precision", "recall")}
    assert set(raw["tolerance"]) == names


# --- e1_evaluate on fakes --------------------------------------------------------------


def _draft(number: str, title: str = "Bezug") -> dict[str, Any]:
    return {**valid_draft(title), "number": number}


GOLD = {
    "stromnetz-berlin:1": _draft("1"),
    "stromnetz-berlin:2": _draft("2"),
    "sachsennetze:2-1": {**_draft("2-1"), "operator": "sachsennetze"},
}
KEYS = ["stromnetz-berlin:1", "stromnetz-berlin:2", "stromnetz-berlin:3", "sachsennetze:2-1"]


class Extract:
    def __init__(self, found: dict[str, dict[str, Any]]) -> None:
        self.found, self.calls = found, []  # type: list[tuple[Any, str]]

    def __call__(self, client: Any, operator: str) -> dict[str, Any]:
        self.calls.append((client, operator))
        return {k: v for k, v in self.found.items() if k.startswith(operator + ":")}


def _gold(keys: Any) -> dict[str, Any]:
    return {k: GOLD[k] for k in keys if k in GOLD}


def test_each_operator_is_extracted_once_with_the_gate_client() -> None:
    extract = Extract({})
    client = object()
    gate_e1.e1_evaluate(KEYS, gold=_gold, extract=extract)(client)
    assert sorted(op for _, op in extract.calls) == ["sachsennetze", "stromnetz-berlin"]
    assert all(c is client for c, _ in extract.calls)


def test_the_report_scores_the_drafts_of_the_keys() -> None:
    extract = Extract(
        {
            "stromnetz-berlin:1": _draft("1"),  # exact
            "stromnetz-berlin:2": _draft("2", title="wrong"),  # a title miss
            "stromnetz-berlin:9": _draft("9"),  # not in the subset: ignored
        }
    )
    report = gate_e1.e1_evaluate(KEYS, gold=_gold, extract=extract)(object())
    assert report["cases"] == [
        {"key": "stromnetz-berlin:1", "passed": True},
        {"key": "stromnetz-berlin:2", "passed": False},
        {"key": "sachsennetze:2-1", "passed": False},  # no draft: a miss
    ]  # stromnetz-berlin:3 has no gold: left out (a baseline case missing now regresses)
    metrics = report["metrics"]
    assert metrics["exact_match"] == pytest.approx(1 / 3)
    assert metrics["title_recall"] == pytest.approx(1 / 3)
    assert all(isinstance(v, float) for v in metrics.values())
    assert set(metrics) == {"exact_match"} | {
        f"{f}_{r}" for f in FIELDS for r in ("precision", "recall")
    }


def test_a_rate_with_nothing_to_count_is_one() -> None:
    fields = {name: FieldScore(tp=0, fp=0, fn=0) for name in FIELDS}
    fields["lbs"] = FieldScore(tp=1, fp=1, fn=3)
    flat = gate_e1.flat_metrics(Summary(fields=fields, exact_match=None, count=0))
    assert flat["exact_match"] == 0.0
    assert flat["title_precision"] == 1.0 and flat["title_recall"] == 1.0
    assert flat["lbs_precision"] == 0.5 and flat["lbs_recall"] == 0.25


def test_a_degraded_extraction_fails_the_armed_gate(tmp_path: Path) -> None:
    """The ticket's test on the default suite: a worse extraction regresses its cases."""
    keys = ["stromnetz-berlin:1", "stromnetz-berlin:2"]
    good = Extract({k: GOLD[k] for k in keys})
    bad = Extract({k: _draft(k.rsplit(":", 1)[1], title="guess") for k in keys})
    recorded = gate_e1.e1_evaluate(keys, gold=_gold, extract=good)(object())
    path = tmp_path / "baseline.json"
    tolerance = {name: 0.0 for name in recorded["metrics"]}
    path.write_text(
        json.dumps({"suite": gate_e1.SUITE, "recorded": "synthetic", **recorded,
                    "tolerance": tolerance}),
        encoding="utf-8",
    )  # fmt: skip
    baseline = gate.load_baseline(path)
    args: dict[str, Any] = {"client_for": lambda _: object(), "live": False, "max_eur": 1.0}
    change = ["backend/src/mkc/extraction/validate.py"]
    same = gate.run_gate(
        change, baseline=baseline, pr_body=None,
        evaluate=gate_e1.e1_evaluate(keys, gold=_gold, extract=good), **args,
    )  # fmt: skip
    assert same.passed is True
    worse = gate.run_gate(
        change, baseline=baseline, pr_body=None,
        evaluate=gate_e1.e1_evaluate(keys, gold=_gold, extract=bad), **args,
    )  # fmt: skip
    assert worse.passed is False
    assert all(k in "\n".join(worse.lines) for k in keys)
