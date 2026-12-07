"""MKC-548 (lane H, ruling H-16-1), guards: every form PR #539's review refused stays refused.

H-16-1 narrows G-17 to text outside block scalars; H-16-4 gives the lane no mutation pass,
so this file lists every form of the three PR #539 reviews in one place: round 1 F1 (a gate
step the reader can't find), F2 (quoted `needs`, `shell`, `if`), F3 (masking the gate's exit
code), F4 (a cron continued on the next line), the round 1 restore forms, and round 2 R2-1
(quoted keys after `{` or `,`, `? ` keys, anchors and aliases, a flow mapping over several
lines). Each variant is valid YAML (PyYAML reads it); the check must report a new problem.
These pass today and must still pass after the change.
"""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from tests.test_workflow_checks_520 import (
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

G = 'uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"'
S = "bash scripts/restore_test.sh"
GATE_STEP = "      - name: Eval gate\n"
GATE_HEAD = f"  {JOB}:\n"
GATE_DEFAULTS = "    defaults:\n      run:\n        working-directory: backend\n"
FRONTEND = "  frontend:\n"
RESTORE_JOB_ENV = "    env:\n      MKC_RESTORE_CONTAINER: mkc-restore-test\n"
CRON = re.compile(r'- cron: "[^"]*"[^\n]*')


def _ci() -> str:
    return _with_job()


def _gate(new: str) -> str:
    return _gate_variant(GATE_RUN, new)


def _ci_top(block: str) -> str:
    return _replace(_ci(), "\njobs:\n", f"\n{block}\njobs:\n")


def _gate_defaults(new: str) -> str:
    """Change the gate job's own `defaults` (an earlier job has the same block)."""
    return _gate_variant(GATE_DEFAULTS, new)


def _gate_steps_moved(shift: int, mask: bool = True) -> str:
    """The gate job's steps at the `steps:` key's indent (-2) or two columns deeper (+2)."""
    text = _ci()
    job = text.split(GATE_HEAD, 1)[1].split("\n\n", 1)[0] + "\n"
    head, steps = job.split("    steps:\n", 1)
    moved = "".join(
        (line[2:] if shift < 0 else "  " + line) if line.strip() else line
        for line in steps.splitlines(True)
    )
    if mask:
        moved = moved.replace(f"run: {G}\n", f"run: {G} || true\n")
    return _replace(text, job, head + "    steps:\n" + moved)


CI_FORMS: dict[str, Callable[[], str]] = {
    # round 1, F1: the gate step in a layout the step reader does not read
    "F1-two-spaces-after-the-dash": lambda: _replace(
        _gate(""), GATE_STEP, f"      -  name: Eval gate\n         run: {G} || true\n"
    ),
    "F1-flow-step": lambda: _replace(
        _gate(""), GATE_STEP, "      - {name: Eval gate, run: '" + G + " || true'}\n"
    ),
    "F1-quoted-run": lambda: _gate(f'        "run": {G} || true\n'),
    "F1-steps-at-the-key-indent": lambda: _gate_steps_moved(-2),
    "F1-steps-at-the-key-indent-exact": lambda: _gate_steps_moved(-2, mask=False),
    "F1-steps-two-deeper": lambda: _gate_steps_moved(2),
    # round 1, F2: quoted keys
    "F2-double-quoted-needs": lambda: _replace(
        _ci(), GATE_HEAD, GATE_HEAD + '    "needs": [backend]\n'
    ),
    "F2-single-quoted-needs": lambda: _replace(
        _ci(), GATE_HEAD, GATE_HEAD + "    'needs': [backend]\n"
    ),
    "F2-quoted-shell-on-the-step": lambda: _gate('        "shell": sh\n' + GATE_RUN),
    "F2-quoted-if-on-the-step": lambda: _gate('        "if": false\n' + GATE_RUN),
    "F2-quoted-continue-on-error": lambda: _gate('        "continue-on-error": true\n' + GATE_RUN),
    "F2-quoted-job-name": lambda: _replace(_ci(), GATE_HEAD, '  "eval-gate":\n'),
    "F2-job-flow-defaults-shell": lambda: _gate_defaults(
        "    defaults: {run: {working-directory: backend, shell: sh}}\n"
    ),
    # round 1, F3: anything but the exact gate command
    "F3-and-echo-then-a-line": lambda: _gate(
        f"        run: |\n          {G} && echo ok\n          echo done\n"
    ),
    "F3-if": lambda: _gate(f"        run: if {G}; then echo ok; fi\n"),
    "F3-bang": lambda: _gate(f"        run: '! {G}'\n"),
    "F3-background": lambda: _gate(f"        run: {G} &\n"),
    "F3-command-substitution": lambda: _gate(f"        run: echo $({G})\n"),
    "F3-trap": lambda: _gate(f"        run: |\n          trap 'exit 0' EXIT\n          {G}\n"),
    "F3-shopt": lambda: _gate(
        f"        run: |\n          shopt -uo errexit\n          {G}\n          true\n"
    ),
    "F3-semicolon-true": lambda: _gate(f"        run: {G}; true\n"),
    "F3-or-true": lambda: _gate(f"        run: {G} || true\n"),
    "F3-tee": lambda: _gate(f"        run: {G} | tee x\n"),
    "F3-continuation-or-true": lambda: _gate(f"        run: {G}\n          || true\n"),
    "F3-set-plus-e": lambda: _gate(
        f"        run: |\n          set +e\n          {G}\n          true\n"
    ),
    "F3-quoted-command-or-true": lambda: _gate(f"        run: '{G} || true'\n"),
    "F3-folded-or-true": lambda: _gate(f"        run: >\n          {G}\n          || true\n"),
    "F3-live": lambda: _gate(f"        run: {G} --live\n"),
    "F3-second-gate-step-masked": lambda: _replace(
        _ci(), GATE_STEP + GATE_RUN, GATE_STEP + GATE_RUN + f"      - run: {G} || true\n"
    ),
    "F3-gate-only-in-the-name": lambda: _replace(
        _ci(),
        GATE_STEP + GATE_RUN,
        "      - name: uv run mkc eval gate\n        env:\n          X: $GITHUB_EVENT_PATH\n"
        "        run: 'true'\n",
    ),
    "F3-alias-run": lambda: _replace(
        _gate("        run: *g\n"), FRONTEND, FRONTEND + f"    env:\n      X: &g '{G} || true'\n"
    ),
    # round 2, R2-1: spellings the text reader can't see
    "R2-gate-flow-defaults-quoted-shell": lambda: _gate_defaults(
        '    defaults: {run: {working-directory: backend, "shell": sh}}\n'
    ),
    "R2-top-quoted-defaults": lambda: _ci_top('"defaults":\n  run:\n    shell: sh\n'),
    "R2-top-defaults-quoted-shell": lambda: _ci_top('defaults:\n  run:\n    "shell": sh\n'),
    "R2-top-flow-defaults-quoted-shell": lambda: _ci_top('defaults: {run: {"shell": sh}}\n'),
    "R2-top-flow-over-several-lines": lambda: _ci_top(
        'defaults: {\n  run: {\n    "shell": sh } }\n'
    ),
    "R2-top-complex-key-defaults": lambda: _ci_top("? defaults\n:\n  run:\n    shell: sh\n"),
    "R2-gate-complex-key-needs": lambda: _replace(
        _ci(), GATE_HEAD, GATE_HEAD + "    ? needs\n    : [backend]\n"
    ),
    "R2-gate-complex-key-shell-in-defaults": lambda: _gate_defaults(
        GATE_DEFAULTS + "        ? shell\n        : sh\n"
    ),
    "R2-gate-complex-key-defaults": lambda: _gate_defaults(
        "    ? defaults\n    : {run: {working-directory: backend, shell: sh}}\n"
    ),
    "R2-gate-defaults-alias-anchor-in-another-job": lambda: _replace(
        _gate_defaults("    defaults: *d\n"),
        FRONTEND,
        FRONTEND + "    env:\n      X: &d {run: {working-directory: backend, shell: sh}}\n",
    ),
    "R2-top-defaults-alias-after-jobs": lambda: (
        _replace(
            _ci(),
            FRONTEND,
            FRONTEND + "    env:\n      X: &d\n        run:\n          working-directory: .\n"
            "          shell: sh\n",
        ).rstrip("\n")
        + "\n\ndefaults: *d\n"
    ),
    "R2-quoted-key-in-another-job": lambda: _replace(
        _ci(), FRONTEND, FRONTEND + '    env:\n      "X": y\n'
    ),
}


@pytest.mark.parametrize("name", sorted(CI_FORMS))
def test_a_pr_539_form_in_ci_stays_refused(tmp_path: Path, name: str) -> None:
    text = CI_FORMS[name]()
    yaml.safe_load(text)
    assert _new_problems(tmp_path, text), name


def _restore(new: str) -> str:
    return _replace(_restore_text(), SCRIPT_RUN, new)


def _restore_step_two_spaces() -> str:
    """The script step with two spaces after its dash (its keys one column deeper)."""
    text = _restore_text()
    start = text.index("      - name: Restore the latest")
    end = text.index(SCRIPT_RUN) + len(SCRIPT_RUN)
    step = text[start:end].replace(SCRIPT_RUN, f"        run: {S}; exit 0\n")
    lines = step.splitlines(True)
    moved = lines[0].replace("      - ", "      -  ", 1) + "".join(" " + line for line in lines[1:])
    return text[:start] + moved + text[end:]


def _cron(value: str) -> str:
    text = _restore_text()
    assert CRON.search(text), "the head's restore test no longer has a quoted cron"
    return CRON.sub(lambda _: "- cron: " + value, text, count=1)


RESTORE_FORMS: dict[str, Callable[[], str]] = {
    # round 1: the script step's command, its shell and its `if`
    "R1-exit-0": lambda: _restore(f"        run: {S}; exit 0\n"),
    "R1-pipe-cat": lambda: _restore(f"        run: {S} | cat\n"),
    "R1-block-exit-0": lambda: _restore(f"        run: |\n          {S}\n          exit 0\n"),
    "R1-step-shell": lambda: _restore("        shell: sh\n" + SCRIPT_RUN),
    "R1-two-spaces-after-the-dash": lambda: _restore_step_two_spaces(),
    "F2-quoted-shell-true": lambda: _restore('        "shell": "true {0}"\n' + SCRIPT_RUN),
    "F2-quoted-if-on-the-step": lambda: _restore('        "if": false\n' + SCRIPT_RUN),
    "F2-quoted-job-if": lambda: _replace(
        _restore_text(), "    if: github.repository", '    "if": github.repository'
    ),
    # round 1, F4: the cron
    "F4-continuation": lambda: _cron("17 5 3 * *\n        2"),
    "F4-continuation-one-deeper": lambda: _cron("17 5 3 * *\n       2"),
    "F4-continuation-after-a-blank-line": lambda: _cron("17 5 3 * *\n\n        2"),
    "F4-folded": lambda: _cron(">-\n        0 0 31 2 *"),
    "F4-quoted-cron-key": lambda: _cron('"0 0 31 2 *"').replace("- cron:", '- "cron":'),
    "F4-flow-item": lambda: _cron("'x'").replace("- cron: 'x'", "- {cron: '0 0 31 2 *'}"),
    "F4-second-item-quoted-key": lambda: _cron('"17 5 3 * *"\n    - "cron": "0 0 31 2 *"'),
    # round 2, R2-1
    "R2-job-flow-defaults-quoted-shell": lambda: _replace(
        _restore_text(),
        RESTORE_JOB_ENV,
        '    defaults: {run: {"shell": "true {0}"}}\n' + RESTORE_JOB_ENV,
    ),
    "R2-top-flow-defaults-quoted-shell": lambda: _replace(
        _restore_text(), "\njobs:\n", '\ndefaults: {run: {"shell": "true {0}"}}\n\njobs:\n'
    ),
    "R2-job-defaults-alias": lambda: _replace(
        _restore_text(),
        RESTORE_JOB_ENV,
        RESTORE_JOB_ENV + "      X: &d {run: {working-directory: .}}\n    defaults: *d\n",
    ),
    "R2-complex-key-shell-on-the-step": lambda: _restore(
        "        ? shell\n        : 'true {0}'\n" + SCRIPT_RUN
    ),
    "R2-complex-key-shell-in-job-defaults": lambda: _replace(
        _restore_text(),
        RESTORE_JOB_ENV,
        "    defaults:\n      run:\n        ? shell\n        : 'true {0}'\n" + RESTORE_JOB_ENV,
    ),
    "R2-complex-key-if-on-the-step": lambda: _restore(
        "        ? if\n        : false\n" + SCRIPT_RUN
    ),
}


@pytest.mark.parametrize("name", sorted(RESTORE_FORMS))
def test_a_pr_539_form_in_the_restore_test_stays_refused(tmp_path: Path, name: str) -> None:
    text = RESTORE_FORMS[name]()
    yaml.safe_load(text)
    assert _restore_problems(tmp_path, text), name
