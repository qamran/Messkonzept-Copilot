"""MKC-520 review round 2 (PR #539, FAIL R2-1), red tests for the coordinator's ruling G-17.

R2-1: a rule that looks for a key (`shell`, `needs`, `defaults`) still failed open on spellings
the text reader can't see: a quoted key after `{` or `,`, a `? ` complex key, an anchor and
an alias. G-17 ends it with one blunt fail-closed rule: in `restore-test.yml` and in
`ci.yml`, ANY quoted mapping key (`"x":` or `'x':` as a key, not a colon inside a quoted
value), ANY `? ` complex-key line and ANY anchor (`&name`) or alias (`*name`) is refused.
The real workflows use none of them, so they keep passing.

The cases are the reviewer's probes (`probe3.py`, `probe4.py`); each was read with PyYAML
as the workflow it looks like.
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
    _with_job,
)

RESTORE_JOB_ENV = "    env:\n      MKC_RESTORE_CONTAINER: mkc-restore-test\n"
GATE_DEFAULTS = "    defaults:\n      run:\n        working-directory: backend\n"
GATE_HEAD = f"  {JOB}:\n"


def _gate_refused(tmp_path: Path, text: str) -> list[str]:
    return [p for p in _new_problems(tmp_path, text) if f"'{JOB}'" in p]


def _top(text: str, block: str) -> str:
    assert "\njobs:\n" in text
    return text.replace("\njobs:\n", f"\n{block}\njobs:\n", 1)


# --- restore-test.yml ---------------------------------------------------------------------------

RESTORE_CASES = {
    "job-defaults-flow-quoted-shell": lambda t: _replace(
        t, RESTORE_JOB_ENV, '    defaults: {run: {"shell": "true {0}"}}\n' + RESTORE_JOB_ENV
    ),
    "top-defaults-flow-quoted-shell": lambda t: _top(t, 'defaults: {run: {"shell": "true {0}"}}\n'),
    "single-quoted-key-after-comma": lambda t: _replace(
        t,
        RESTORE_JOB_ENV,
        "    defaults: {run: {working-directory: ., 'shell': sh}}\n" + RESTORE_JOB_ENV,
    ),
    "complex-key-on-the-step": lambda t: _replace(
        t, SCRIPT_RUN, "        ? if\n        : false\n" + SCRIPT_RUN
    ),
    "anchor-and-alias": lambda t: _replace(
        t,
        RESTORE_JOB_ENV,
        "    env: &e\n      MKC_RESTORE_CONTAINER: mkc-restore-test\n",
    ),
}


@pytest.mark.parametrize("name", sorted(RESTORE_CASES))
def test_a_spelling_the_reader_cant_see_is_refused_in_the_restore_test(
    tmp_path: Path, name: str
) -> None:
    text = RESTORE_CASES[name](_restore_text())
    assert _restore_problems(tmp_path, text), name


def test_an_alias_in_the_restore_test_is_refused(tmp_path: Path) -> None:
    text = _replace(_restore_text(), RESTORE_JOB_ENV, "    defaults: *d\n" + RESTORE_JOB_ENV)
    assert _restore_problems(tmp_path, text)


# --- ci.yml (the gate job, the top level and anywhere in the file) ---------------------------


def _gate_defaults(new: str) -> str:
    """Change the gate job's own `defaults` (MKC-548, ruling H-16-7): the first matching
    block in the file is the `backend` job's, not the gate job's."""
    return _gate_variant(GATE_DEFAULTS, new)


CI_CASES = {
    "gate-defaults-flow-quoted-shell": lambda: _gate_defaults(
        '    defaults: {run: {working-directory: backend, "shell": sh}}\n'
    ),
    "top-quoted-defaults": lambda: _top(_with_job(), '"defaults":\n  run:\n    shell: sh\n'),
    "top-defaults-quoted-shell": lambda: _top(_with_job(), 'defaults:\n  run:\n    "shell": sh\n'),
    "top-defaults-flow-quoted-shell": lambda: _top(_with_job(), 'defaults: {run: {"shell": sh}}\n'),
    "top-complex-key-defaults": lambda: _top(_with_job(), "? defaults\n: run:\n    shell: sh\n"),
    "gate-complex-key-needs": lambda: _with_job().replace(
        GATE_HEAD, GATE_HEAD + "    ? needs\n    : [backend]\n", 1
    ),
    "gate-defaults-alias": lambda: _gate_defaults("    defaults: *d\n"),
    "anchor-in-another-job": lambda: _with_job().replace(
        "  frontend:\n", "  frontend:\n    env: &d\n      A: b\n", 1
    ),
    "quoted-key-in-another-job": lambda: _with_job().replace(
        "  frontend:\n", '  frontend:\n    env:\n      "X": y\n', 1
    ),
}


@pytest.mark.parametrize("name", sorted(CI_CASES))
def test_a_spelling_the_reader_cant_see_is_refused_in_ci(tmp_path: Path, name: str) -> None:
    assert _gate_refused(tmp_path, CI_CASES[name]()), name


# --- guards: what the rule must not catch ---------------------------------------------------


@pytest.mark.parametrize(
    "run",
    [
        '        run: echo "a: b" && ls scripts/check_*.py 2>&1\n',
        '        run: test -n "$A" && echo ok &> /dev/null\n',
    ],
)
def test_shell_text_in_another_step_is_not_refused(tmp_path: Path, run: str) -> None:
    step = "      - " + run.lstrip()
    text = _with_job().replace("      - name: Eval gate\n", step + "      - name: Eval gate\n", 1)
    assert "      - run: " in text
    assert _gate_refused(tmp_path, text) == []


def test_a_quoted_value_with_a_colon_is_not_refused(tmp_path: Path) -> None:
    text = _gate_variant(GATE_RUN, GATE_RUN + "        timeout-minutes: 10\n")
    text = text.replace("      - name: Eval gate\n", '      - name: "Eval: gate"\n', 1)
    assert _gate_refused(tmp_path, text) == []
