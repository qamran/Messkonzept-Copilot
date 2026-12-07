"""MKC-520 (lane G), gap tests from the test agent's mutation pass (ruling G-5).

- M3 (survived): the `run:` value ends at the next key of the same step (indent 8). If a key
  after `run:` were read as a continuation line, a valid step that lists `run:` before
  `env:` or `timeout-minutes:` would be refused (restore) or read as part of the gate command.
- M13c and M18 (survived): `ERREXIT_OFF` also catches `+e` combined with other flags
  (`set +eu`, `set +ex`) and after another flag (`set -u +e`, `set -x +o errexit`); only
  `set +e` and `set +o errexit` were tested.

After review round 1 (ruling G-13) the gate step's command is exact, which replaces
`ERREXIT_OFF`: these forms stay refused, and so does any other `set` line before the gate.
"""

from pathlib import Path

import pytest

from tests.test_workflow_checks_520 import (
    GATE_RUN,
    JOB,
    SCRIPT_RUN,
    _gate_variant,
    _new_problems,
    _replace,
    _restore_problems,
    _restore_text,
)

STEP_ENV = (
    "        env:\n"
    "          MKC_BACKUP_READ_URL: ${{ secrets.MKC_BACKUP_READ_URL }}\n"
    "          MKC_RESTORE_DIR: ${{ runner.temp }}/mkc-restore\n"
)
GATE_COMMAND = 'uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"'


# --- M3: a key after `run:` is not part of the command --------------------------------------


def test_a_restore_step_with_env_after_run_passes(tmp_path: Path) -> None:
    text = _replace(_restore_text(), STEP_ENV + SCRIPT_RUN, SCRIPT_RUN + STEP_ENV)
    assert _restore_problems(tmp_path, text) == []


def test_a_restore_step_with_a_key_after_run_passes(tmp_path: Path) -> None:
    text = _replace(_restore_text(), SCRIPT_RUN, SCRIPT_RUN + "        timeout-minutes: 15\n")
    assert _restore_problems(tmp_path, text) == []


def test_a_gate_step_with_a_key_after_run_passes(tmp_path: Path) -> None:
    text = _gate_variant(GATE_RUN, GATE_RUN + "        timeout-minutes: 10\n")
    assert not [p for p in _new_problems(tmp_path, text) if f"'{JOB}'" in p]


# --- M13c, M18: errexit turned off with other flags -----------------------------------------


@pytest.mark.parametrize("off", ["set +eu", "set +ex", "set -u +e", "set -x +o errexit"])
def test_errexit_off_with_other_flags_is_refused(tmp_path: Path, off: str) -> None:
    block = f"        run: |\n          {off}\n          {GATE_COMMAND}\n          true\n"
    found = _new_problems(tmp_path, _gate_variant(GATE_RUN, block))
    assert any(f"'{JOB}'" in p and "set" in p for p in found), f"{off}: {found}"


# Changed by the development agent after review round 1 (ruling G-13): the gate step's
# command is exact, so any `set` line before it is refused, even one that leaves errexit on.
@pytest.mark.parametrize("on", ["set -eu", "set -x", "set -o pipefail"])
def test_any_set_line_before_the_gate_is_refused(tmp_path: Path, on: str) -> None:
    block = f"        run: |\n          {on}\n          {GATE_COMMAND}\n"
    found = _new_problems(tmp_path, _gate_variant(GATE_RUN, block))
    assert any(f"'{JOB}'" in p for p in found), f"{on}: {found}"
