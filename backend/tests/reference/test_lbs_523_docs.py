"""MKC-523: CI runs the image test, and the docs say why `lbs_structure` stays empty.

- Ruling A-2: CI's `image` job has a step that sets `MKC_TEST_IMAGE` and runs
  `tests/reference/test_lbs_in_image.py` (else that test runs nowhere).
- Ruling A-3 (item 2, option (b)): decision 50's row and the runbook say the table
  `lbs_structure` stays empty until a ticket reads it (the runbook names `mkc-load-lbs`), and
  the restore minimum stays 0. Keyed on words, not on sentences.
- Rows 237-239 (lane A's block) each name MKC-523 or say "not used".
"""

import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
CI = ROOT / ".github" / "workflows" / "ci.yml"
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
MINIMUMS = ROOT / "scripts" / "restore_minimums.txt"


def _image_steps() -> list[dict[str, Any]]:
    workflow = yaml.safe_load(CI.read_text(encoding="utf-8"))
    return list(workflow["jobs"]["image"]["steps"])


def test_the_image_job_runs_the_lbs_image_test() -> None:
    steps = [
        s
        for s in _image_steps()
        if "MKC_TEST_IMAGE" in (s.get("env") or {}) and "pytest" in str(s.get("run", ""))
    ]
    assert steps, "the image job needs a step with MKC_TEST_IMAGE that runs pytest"
    assert any("test_lbs_in_image" in str(s["run"]) for s in steps), (
        "that step must run tests/reference/test_lbs_in_image.py"
    )


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, f"one row {number} in the decision log"
    return rows[0]


def test_decision_50_says_the_table_stays_empty() -> None:
    row = _row(50)
    assert "MKC-523" in row, "row 50 names MKC-523"
    assert "lbs_structure" in row and re.search(r"\bempty\b", row), (
        "row 50 says `lbs_structure` stays empty until a ticket reads it"
    )


def test_the_runbook_says_the_table_stays_empty() -> None:
    paragraphs = re.split(r"\n\s*\n", RUNBOOK.read_text(encoding="utf-8"))
    found = [
        p
        for p in paragraphs
        if "lbs_structure" in p and "mkc-load-lbs" in p and re.search(r"\bempty\b", p)
    ]
    assert found, (
        "a runbook paragraph names `lbs_structure`, `mkc-load-lbs` and says the table stays"
        " empty until a ticket reads it"
    )


def test_the_restore_minimum_stays_0() -> None:
    lines = [ln.strip() for ln in MINIMUMS.read_text(encoding="utf-8").splitlines()]
    assert "lbs_structure|0" in lines


def test_the_lanes_decision_rows() -> None:
    rows = [_row(n) for n in (237, 238, 239)]
    for row in rows:
        assert "MKC-523" in row or "not used" in row, row
    assert any("MKC-523" in row for row in rows), "at least one of 237-239 records MKC-523"
