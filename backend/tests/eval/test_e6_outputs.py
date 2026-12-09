"""MKC-620.1: the E6 report keeps what each candidate produced per concept, so the Fable
judge (a separate pass over the per-provider reports, the user's choices of 09.12.2026)
can grade it without calling the candidates again.

- `extract_vision`: `outputs[<gold key>]` is the candidate's draft body.
- `infer_lbs`: `outputs[<case key>]` holds the facts the model saw (the gold with its
  printed codes masked, as E2 sends it) and each inferred code with its rationale.
- A candidate that did not run (`max_eur`, `replay_miss`, `model_error`) has no outputs.
"""

from pathlib import Path
from typing import Any

from tests.eval.e6_fixtures import BAD, GOOD, INFER_A, KEYS, Fleet
from tests.eval.test_e6_runner import rows, run


def test_extraction_rows_keep_each_draft(tmp_path: Path) -> None:
    report = run(tmp_path, Fleet())
    found = rows(report)
    for model in (GOOD, BAD):
        outputs = found[("extract_vision", model)]["outputs"]
        assert sorted(outputs) == sorted(KEYS)
        assert all(isinstance(body, dict) and body for body in outputs.values())


def test_lbs_rows_keep_facts_and_rationales(tmp_path: Path) -> None:
    report = run(tmp_path, Fleet())
    outputs: dict[str, Any] = rows(report)[("infer_lbs", INFER_A)]["outputs"]
    assert outputs, "every E2 case the model answered is kept"
    for case in outputs.values():
        assert "lbs" not in case["facts"], "the facts are masked, as E2 sends them"
        assert case["codes"], "the inferred codes"
        for code in case["codes"]:
            assert code["code"] and "rationale" in code


def test_a_candidate_that_did_not_run_keeps_no_outputs(tmp_path: Path) -> None:
    report = run(tmp_path, Fleet(), max_eur=1e-9)
    for case in report["cases"]:
        if case["status"] != "ran":
            assert case["outputs"] == {}
