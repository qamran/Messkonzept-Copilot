"""MKC-520 review round 1 (PR #539, FAIL), red tests for the coordinator's rulings G-13 to G-15.

- G-13 (F1, F3): the gate step's command is exact, as decision 249 does for the restore step:
  `uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"`, on the `run:` line
  or alone in a `run: |` block. Anything else is refused: `&& echo ok`, `if`, `!`, `&`,
  `$(...)`, `trap`, `shopt -uo errexit`, without listing them.
- G-14 (F1, F2): the check reads fail-closed. A gate step it can't read (two spaces after the
  dash, a flow-style step, steps at the `steps:` key's own indent) is a problem, not a pass;
  a quoted key (`"run"`, `"needs"`, `"shell"`) is refused in the gate job and anywhere in
  `restore-test.yml`.
- G-15 (F4): a cron line continued on a deeper next line is refused.

Each mutant was read with PyYAML by the reviewer as the workflow it looks like (PR #539,
comment 7470197169).
"""

from pathlib import Path

import pytest

from tests.test_workflow_checks_520 import (
    CRON,
    GATE_RUN,
    JOB,
    SCRIPT_RUN,
    _gate_variant,
    _job,
    _new_problems,
    _replace,
    _restore_problems,
    _restore_text,
    _with_job,
)

GATE_COMMAND = 'uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"'
GATE_STEP = f"      - name: Eval gate\n{GATE_RUN}"


def _gate_refused(tmp_path: Path, text: str) -> list[str]:
    return [p for p in _new_problems(tmp_path, text) if f"'{JOB}'" in p]


def _block(*lines: str) -> str:
    return "        run: |\n" + "".join(f"          {line}\n" for line in lines)


# --- G-13: the gate's command is exact --------------------------------------------------------

F3_FORMS = {
    "and-echo-then-true": _block(f"{GATE_COMMAND} && echo ok", "true"),
    "if-then": _block(f"if {GATE_COMMAND}; then echo ok; fi"),
    "negated": f"        run: ! {GATE_COMMAND}\n",
    "background": f"        run: {GATE_COMMAND} &\n",
    "command-substitution": f"        run: echo $({GATE_COMMAND})\n",
    "trap": _block("trap 'exit 0' EXIT", GATE_COMMAND),
    "shopt": _block("shopt -uo errexit", GATE_COMMAND, "true"),
    "other-base": "        run: uv run mkc eval gate --base origin/dev"
    ' --event "$GITHUB_EVENT_PATH"\n',
    "second-command": _block(GATE_COMMAND, "echo done"),
}


@pytest.mark.parametrize("name", sorted(F3_FORMS))
def test_a_gate_command_other_than_the_exact_one_is_refused(tmp_path: Path, name: str) -> None:
    found = _gate_refused(tmp_path, _gate_variant(GATE_RUN, F3_FORMS[name]))
    assert found, f"{name}: the gate step must run exactly {GATE_COMMAND!r}"


@pytest.mark.parametrize("block", ["        run: |\n", "        run: |-\n"])
def test_the_exact_gate_command_alone_in_a_block_passes(tmp_path: Path, block: str) -> None:
    text = _gate_variant(GATE_RUN, f"{block}          {GATE_COMMAND}\n")
    assert _gate_refused(tmp_path, text) == []


# --- G-14: layouts the check can't read are refused -------------------------------------------


def _gate_layout(new_step: str) -> str:
    return _gate_variant(GATE_STEP, new_step)


LAYOUTS = {
    "two-spaces-after-dash": f"      -  name: Eval gate\n         run: {GATE_COMMAND} || true\n",
    "flow-step": f"      - {{name: Eval gate, run: '{GATE_COMMAND} || true'}}\n",
    "quoted-run-key": f'      - name: Eval gate\n        "run": {GATE_COMMAND} || true\n',
}


@pytest.mark.parametrize("name", sorted(LAYOUTS))
def test_a_gate_step_in_a_layout_the_check_cant_read_is_refused(tmp_path: Path, name: str) -> None:
    assert _gate_refused(tmp_path, _gate_layout(LAYOUTS[name])), name


def test_gate_steps_at_the_steps_keys_own_indent_are_refused(tmp_path: Path) -> None:
    text = _with_job()
    job = _job(text)
    steps_at = job.index("    steps:\n") + len("    steps:\n")
    body = job[steps_at:].replace(GATE_RUN, GATE_RUN.rstrip("\n") + " || true\n", 1)
    shifted = "".join(
        line[2:] + "\n" if line.startswith("  ") else line + "\n"
        for line in body.rstrip("\n").split("\n")
    )
    assert shifted.startswith("    - ")
    new = text.replace(job, job[:steps_at] + shifted, 1)
    assert _gate_refused(tmp_path, new)


def test_a_quoted_needs_key_on_the_gate_is_refused(tmp_path: Path) -> None:
    text = _with_job().replace(f"  {JOB}:\n", f'  {JOB}:\n    "needs": [backend]\n', 1)
    assert _gate_refused(tmp_path, text)


def test_a_quoted_shell_key_on_the_gate_step_is_refused(tmp_path: Path) -> None:
    text = _gate_variant(GATE_RUN, GATE_RUN + '        "shell": sh\n')
    assert _gate_refused(tmp_path, text)


def test_a_quoted_shell_key_on_the_restore_step_is_refused(tmp_path: Path) -> None:
    text = _replace(_restore_text(), SCRIPT_RUN, SCRIPT_RUN + '        "shell": "true {0}"\n')
    assert _restore_problems(tmp_path, text)


# --- G-15: a cron line with a continuation ------------------------------------------------------


def test_a_cron_line_continued_on_the_next_line_is_refused(tmp_path: Path) -> None:
    text = _restore_text()
    match = CRON.search(text)
    assert match
    line_end = text.index("\n", match.end())
    line = text[text.rfind("\n", 0, match.start()) + 1 : line_end]
    plain = line.replace('"', "").split("  #", 1)[0].rstrip()
    new = text.replace(line, plain + "\n        2", 1)
    found = _restore_problems(tmp_path, new)
    assert any("cron" in p for p in found), found
