"""MKC-520 (lane G), the development agent's red tests for the coordinator's rulings G-6 and
G-8, and for gaps found while building items 1 and 4.

- G-6: a workflow-level `defaults: run: shell:` in `ci.yml` applies to the gate job, so it is
  refused like a `shell:` on the job or the step.
- G-8: the restore cron fires every month: minute, hour and day-of-month are one number each,
  the day 1 to 28 (every month has it), the month `*` or `1-12`, and the weekday `*`.
- Item 1: `run:` must be exactly the script on its own line; a plain scalar continued on the
  next, deeper line (`&& curl ...`) is still part of the command. A `shell:` override (step,
  job or workflow `defaults`) would decide how the script runs, so it is refused too.
- Item 4: the whole gate step is read, so a continuation line with `|| true` is refused.
"""

from pathlib import Path

import pytest

from tests.test_workflow_checks_520 import (
    CRON,
    GATE_RUN,
    JOB,
    SCRIPT_RUN,
    _gate_variant,
    _new_problems,
    _replace,
    _restore_problems,
    _restore_text,
    _with_job,
)

WORKFLOW_DEFAULTS_SHELL = "defaults:\n  run:\n    shell: bash {0}\n\njobs:\n"
RESTORE_STEPS = "    steps:\n"


def _with_cron(cron: str) -> str:
    text = _restore_text()
    assert CRON.search(text), "the head's workflow no longer has a quoted cron"
    return CRON.sub(rf"\g<1>{cron}\g<3>", text, count=1)


# --- G-6: a workflow-level shell default in ci.yml -------------------------------------------


@pytest.mark.parametrize(
    "defaults",
    [
        "defaults:\n  run:\n    shell: bash {0}\n",
        "defaults: {run: {shell: bash {0}}}\n",
    ],
)
def test_a_workflow_level_shell_default_is_refused_for_the_gate(
    tmp_path: Path, defaults: str
) -> None:
    text = _with_job()
    assert "\njobs:\n" in text
    text = text.replace("\njobs:\n", f"\n{defaults}\njobs:\n", 1)
    found = _new_problems(tmp_path, text)
    assert any(f"'{JOB}'" in p and "shell" in p for p in found), found


def test_a_workflow_level_working_directory_default_is_not_refused(tmp_path: Path) -> None:
    text = _with_job().replace(
        "\njobs:\n", "\ndefaults:\n  run:\n    working-directory: .\n\njobs:\n", 1
    )
    assert not [p for p in _new_problems(tmp_path, text) if f"'{JOB}'" in p]


# --- item 4: a continued gate line ------------------------------------------------------------


def test_a_gate_line_continued_with_or_true_is_refused(tmp_path: Path) -> None:
    text = _gate_variant(GATE_RUN, GATE_RUN + "          || true\n")
    found = _new_problems(tmp_path, text)
    assert any(f"'{JOB}'" in p for p in found), found


# --- G-8: the cron fires every month --------------------------------------------------------


@pytest.mark.parametrize(
    "cron",
    [
        "0 0 29 * *",  # no 29th in February (most years)
        "0 0 30 * *",
        "0 0 31 * *",
        "17 5 3 * 1",  # a weekday restriction
        "17 5 3 * 1-5",
        "17 5 * * 1",
        "17 5 * * *",  # every day, not a day of the month
        "17 5 3 2 *",  # only February
        "17 5 3 1-6 *",  # half the year
        "17 5 1,15 * *",  # one number per field
        "*/5 5 3 * *",
        "17 */2 3 * *",
    ],
)
def test_a_cron_that_misses_a_month_or_is_not_one_number_is_refused(
    tmp_path: Path, cron: str
) -> None:
    found = _restore_problems(tmp_path, _with_cron(cron))
    assert any("cron" in p for p in found), f"{cron!r}: {found}"


@pytest.mark.parametrize("cron", ["17 5 28 * *", "0 0 1 1-12 *", "59 23 3 * *"])
def test_a_cron_that_fires_every_month_passes(tmp_path: Path, cron: str) -> None:
    assert _restore_problems(tmp_path, _with_cron(cron)) == []


# --- item 1: a continued run line and a shell override -----------------------------------------


def test_a_script_line_continued_on_the_next_line_is_refused(tmp_path: Path) -> None:
    text = _replace(
        _restore_text(), SCRIPT_RUN, SCRIPT_RUN + '          && curl -fsS "$MKC_BACKUP_READ_URL"\n'
    )
    assert _restore_problems(tmp_path, text), "the continuation is part of the command"


@pytest.mark.parametrize(
    "where",
    ["step", "job", "workflow"],
)
def test_a_shell_override_on_the_restore_test_is_refused(tmp_path: Path, where: str) -> None:
    text = _restore_text()
    if where == "step":
        text = _replace(text, SCRIPT_RUN, SCRIPT_RUN + "        shell: bash {0}\n")
    elif where == "job":
        text = _replace(
            text,
            RESTORE_STEPS,
            "    defaults:\n      run:\n        shell: bash {0}\n" + RESTORE_STEPS,
        )
    else:
        text = _replace(text, "\njobs:\n", "\n" + WORKFLOW_DEFAULTS_SHELL)
    found = _restore_problems(tmp_path, text)
    assert any("shell" in p for p in found), f"{where}: {found}"


def test_a_cron_with_non_ascii_digits_is_refused(tmp_path: Path) -> None:
    cron = chr(0x661) + chr(0x667) + " 5 3 * *"  # Arabic-Indic 17: Python's \d accepts it
    found = _restore_problems(tmp_path, _with_cron(cron))
    assert any("cron" in p for p in found), f"{cron!r}: {found}"


# --- G-12: no `set +e` in the gate step ------------------------------------------------------

GATE_COMMAND = 'uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"'


@pytest.mark.parametrize("off", ["set +e", "set +o errexit"])
def test_errexit_turned_off_in_the_gate_step_is_refused(tmp_path: Path, off: str) -> None:
    assert f"        run: {GATE_COMMAND}\n" == GATE_RUN
    block = f"        run: |\n          {off}\n          {GATE_COMMAND}\n          true\n"
    found = _new_problems(tmp_path, _gate_variant(GATE_RUN, block))
    assert any(f"'{JOB}'" in p and "set" in p for p in found), f"{off}: {found}"


def test_a_gate_block_with_only_the_gate_passes(tmp_path: Path) -> None:
    block = f"        run: |\n          {GATE_COMMAND}\n"
    assert not [
        p for p in _new_problems(tmp_path, _gate_variant(GATE_RUN, block)) if f"'{JOB}'" in p
    ]
