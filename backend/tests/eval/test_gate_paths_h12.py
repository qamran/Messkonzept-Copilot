"""MKC-35 (CI eval gate), red tests for ruling H12: more watched paths.

- `backend/data/lbs_structures.yaml` (rules reference data) belongs to the `rules` area.
- The gate's own scorers (`backend/src/mkc/eval/`) and its baseline and subset (`eval/gate/`)
  make the gate run too: a baseline or scorer change must be gated. They are not one of the
  five areas of `GATE_PATHS` (pinned by `test_gate_paths.py`); they live in a second constant,
  `GATE_SELF_PATHS`, and `classify` names them as the area `gate`. Neither needs the live
  path (no prompt or model changed).
- The `eval-gate` job repeats none of these prefixes either (one place: `mkc.eval.gate`).
"""

import importlib
import re
from pathlib import Path
from typing import Any

import pytest


class _LazyGate:
    """`mkc.eval.gate`, imported on first use, so a missing module fails each test."""

    def __getattr__(self, name: str) -> Any:
        return getattr(importlib.import_module("mkc.eval.gate"), name)


gate: Any = _LazyGate()

ROOT = Path(__file__).resolve().parents[3]


def test_lbs_structures_is_rules_data() -> None:
    assert "backend/data/lbs_structures.yaml" in gate.GATE_PATHS["rules"]
    changes = gate.classify(["backend/data/lbs_structures.yaml"])
    assert changes.areas == {"rules"}
    assert changes.run is True
    assert changes.needs_live is False


def test_the_gate_paths_of_its_own_exist() -> None:
    assert set(gate.GATE_SELF_PATHS) == {"backend/src/mkc/eval/", "eval/gate/"}
    for prefix in gate.GATE_SELF_PATHS:
        assert (ROOT / prefix).is_dir(), prefix


@pytest.mark.parametrize(
    "path",
    ["backend/src/mkc/eval/e1.py", "backend/src/mkc/eval/gate.py", "eval/gate/baseline.json"],
)
def test_a_change_to_the_gate_itself_runs_it_on_replay(path: str) -> None:
    changes = gate.classify(["README.md", path])
    assert changes.run is True
    assert changes.areas == {"gate"}
    assert changes.needs_live is False


@pytest.mark.parametrize("path", ["eval/e8/stated.yaml", "eval/reports/x.json", "backend/eval.py"])
def test_other_eval_files_do_not_run_it(path: str) -> None:
    assert gate.classify([path]).run is False


def test_the_job_repeats_none_of_its_own_paths() -> None:
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    found = re.search(r"^  eval-gate:\n((?:    .*\n|\s*\n)*)", ci + "\n", re.MULTILINE)
    assert found, "no eval-gate job"
    job = found.group(1)
    for prefix in gate.GATE_SELF_PATHS:
        assert prefix not in job, f"{prefix}: the path list lives in mkc.eval.gate only"
