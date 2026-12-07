"""MKC-520 (lane G), gap tests from the test agent's mutation pass after review round 1
(rulings G-13 to G-15, code in `7a19fe48`). Each case is refused (or read) by one rule
alone, so it pins that rule; the round 1 tests were also caught by the exact-command rule.

- N2: exactly one step runs the gate; a second `mkc eval gate` step is refused.
- N3: a quoted key on a step's dash line (`- "if": false`) is refused: the step `if:` rule
  reads plain keys only, so a quoted `if` would skip the gate or the restore script.
- N4: a single-quoted key (`'needs':`) is refused like a double-quoted one.
- N6, N10: a flow-style step in the restore test (`- {uses: actions/upload-artifact@...}`)
  is refused: `USES` reads only block-style `uses:`, so the upload and pin rules miss it.
- N9: a quoted key outside the jobs of `restore-test.yml` (a quoted `"push":` trigger) is
  refused: the trigger rule reads plain event names only.
- N12, N13: a cron continued after a blank line, or one column deeper than the `cron` key,
  is refused (PyYAML confirms each form adds the deeper line to the cron).
"""

from pathlib import Path

import yaml

from tests.test_workflow_checks_520 import (
    CRON,
    GATE_RUN,
    JOB,
    _gate_variant,
    _new_problems,
    _replace,
    _restore_problems,
    _restore_text,
    _with_job,
)

GATE_STEP = f"      - name: Eval gate\n{GATE_RUN}"
RESTORE_STEP = "      - name: Restore the latest nightly dump and check the row counts\n"
CLEANUP_STEP = "      - name: Remove the download\n"


def _gate_refused(tmp_path: Path, text: str) -> list[str]:
    return [p for p in _new_problems(tmp_path, text) if f"'{JOB}'" in p]


# --- N2: exactly one gate step ------------------------------------------------------------------


def test_a_second_gate_step_after_the_exact_one_is_refused(tmp_path: Path) -> None:
    extra = "      - run: uv run mkc eval gate --base origin/main || true\n"
    assert _gate_refused(tmp_path, _gate_variant(GATE_RUN, GATE_RUN + extra))


# --- N3, N4: quoted keys ---------------------------------------------------------------------


def test_a_quoted_if_on_the_gate_steps_dash_line_is_refused(tmp_path: Path) -> None:
    new = '      - "if": false\n        name: Eval gate\n' + GATE_RUN
    assert _gate_refused(tmp_path, _gate_variant(GATE_STEP, new))


def test_a_quoted_if_on_the_restore_steps_dash_line_is_refused(tmp_path: Path) -> None:
    new = '      - "if": false\n' + RESTORE_STEP.replace("      - ", "        ", 1)
    assert _restore_problems(tmp_path, _replace(_restore_text(), RESTORE_STEP, new))


def test_a_single_quoted_needs_key_on_the_gate_is_refused(tmp_path: Path) -> None:
    text = _with_job().replace(f"  {JOB}:\n", f"  {JOB}:\n    'needs': [backend]\n", 1)
    assert _gate_refused(tmp_path, text)


# --- N6, N10: a flow-style step in the restore test ------------------------------------------


def test_a_flow_style_upload_step_in_the_restore_test_is_refused(tmp_path: Path) -> None:
    upload = "      - {uses: actions/upload-artifact@" + "0" * 40 + ", with: {path: x}}\n"
    text = _replace(_restore_text(), CLEANUP_STEP, upload + CLEANUP_STEP)
    assert _restore_problems(tmp_path, text)


# --- N9: a quoted key outside the jobs -------------------------------------------------------


def test_a_quoted_push_trigger_on_the_restore_test_is_refused(tmp_path: Path) -> None:
    text = _replace(_restore_text(), "  workflow_dispatch:\n", '  workflow_dispatch:\n  "push":\n')
    assert "push" in yaml.safe_load(text)[True]
    assert _restore_problems(tmp_path, text)


# --- N12, N13: cron continuations -------------------------------------------------------------


def _plain_cron(text: str) -> tuple[str, str]:
    match = CRON.search(text)
    assert match, "the head's workflow no longer has a quoted cron"
    start = text.rfind("\n", 0, match.start()) + 1
    line = text[start : text.index("\n", match.end())]
    return line, line.replace('"', "").split("  #", 1)[0].rstrip()


def _cron_of(text: str) -> str:
    return str(yaml.safe_load(text)[True]["schedule"][0]["cron"])


def test_a_cron_continued_after_a_blank_line_is_refused(tmp_path: Path) -> None:
    text = _restore_text()
    line, plain = _plain_cron(text)
    new = text.replace(line, plain + "\n\n        2", 1)
    assert _cron_of(new).endswith("2"), "YAML adds the deeper line to the cron"
    assert any("cron" in p for p in _restore_problems(tmp_path, new))


def test_a_cron_continued_one_column_deeper_than_its_key_is_refused(tmp_path: Path) -> None:
    text = _restore_text()
    line, plain = _plain_cron(text)
    deeper = " " * (plain.index("cron") + 1)
    new = text.replace(line, plain + "\n" + deeper + "2", 1)
    assert _cron_of(new).endswith("2"), "YAML adds the deeper line to the cron"
    assert any("cron" in p for p in _restore_problems(tmp_path, new))
