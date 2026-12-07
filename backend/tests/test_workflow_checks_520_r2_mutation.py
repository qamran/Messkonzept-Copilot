"""MKC-520 (lane G), gap tests from the test agent's mutation pass after review round 2
(ruling G-17, code in `bc7f4809`).

- R3 (survived): `COMPLEX_KEY` also matches a `? ` complex key on a step's dash line
  (`- ? if` / `: false`): PyYAML reads it as the step's `if: false`, which the step `if:`
  rule can't see, so the restore script would be skipped unseen.
- R4 (survived): `ANCHOR_OR_ALIAS` also matches an anchor right after `{` and an alias
  right after `[` (no blank before them), e.g. `{&k A: b, B: [*k]}` anywhere in `ci.yml`.
"""

from pathlib import Path

import yaml

from tests.test_workflow_checks_520 import (
    JOB,
    _new_problems,
    _replace,
    _restore_problems,
    _restore_text,
    _with_job,
)

RESTORE_STEP = "      - name: Restore the latest nightly dump and check the row counts\n"
FLOW_ANCHOR = "    env: {&k A: b, B: [*k]}\n"


def test_a_complex_if_key_on_the_restore_steps_dash_line_is_refused(tmp_path: Path) -> None:
    new = "      - ? if\n        : false\n" + RESTORE_STEP.replace("      - ", "        ", 1)
    text = _replace(_restore_text(), RESTORE_STEP, new)
    step = yaml.safe_load(text)["jobs"]["restore"]["steps"][1]
    assert step["if"] is False, "PyYAML reads the complex key as the step's 'if:'"
    assert _restore_problems(tmp_path, text)


def test_an_anchor_after_a_brace_and_an_alias_after_a_bracket_are_refused(
    tmp_path: Path,
) -> None:
    assert yaml.safe_load("a:\n" + FLOW_ANCHOR)["a"]["env"] == {"A": "b", "B": ["A"]}
    text = _with_job()
    assert "  frontend:\n" in text
    text = text.replace("  frontend:\n", "  frontend:\n" + FLOW_ANCHOR, 1)
    assert [p for p in _new_problems(tmp_path, text) if f"'{JOB}'" in p]
