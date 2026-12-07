"""MKC-548 (lane H, rulings H-16-1 and H-16-2): where a block scalar starts and ends.

H-16-1 lets text inside a block scalar pass. A reader that finds the block's end in the
wrong place would let a real key through. Each case below puts a quoted key, a `? ` key, an
alias or a tagged key right where the block reader decides: on the header line itself, right
after the block, after a blank line, at the step's key indent after a `- run: |` dash line
(a reader that measured the dash's indent would take it as block text), after a value that
only looks like a header (`name: a |`, a `|` in a comment or in quotes), after an empty
block, and at the top level after a top-level block. PyYAML reads each as the key; the check
must refuse each. The tag cases are red until H-16-2 is built; the others are green today.
"""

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
GATE_BLOCK = f"        run: |\n          {G}\n"
SCRIPT_BLOCK = f"        run: |\n          {S}\n"
FRONTEND = "  frontend:\n"
LINT_STEP = "      - run: npm run lint\n"
TOP_BLOCK = "env:\n  NOTE: |\n    a note\n"


def _gate(new: str) -> str:
    return _gate_variant(GATE_RUN, new)


def _gate_step(text: str) -> dict:
    steps = yaml.safe_load(text)["jobs"][JOB]["steps"]
    return next(s for s in steps if G in str(s.get("run")) or "Eval gate" in str(s.get("name")))


def _frontend_step(text: str, run: str) -> dict:
    return next(s for s in yaml.safe_load(text)["jobs"]["frontend"]["steps"] if s.get("run") == run)


def _ci_top(block: str) -> str:
    return _replace(_with_job(), "\njobs:\n", f"\n{block}\njobs:\n")


def _with_anchor(text: str) -> str:
    return _replace(text, FRONTEND, FRONTEND + "    env:\n      X: &e {A: b}\n")


CI_CASES: dict[str, tuple[Callable[[], str], Callable[[str], bool]]] = {
    "quoted-key-right-after-the-gate-block": (
        lambda: _gate(GATE_BLOCK + '        "if": false\n'),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "complex-key-right-after-the-gate-block": (
        lambda: _gate(GATE_BLOCK + "        ? if\n        : false\n"),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "quoted-key-after-a-blank-line": (
        lambda: _gate(GATE_BLOCK + '\n        "if": false\n'),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "tagged-key-right-after-the-gate-block": (
        lambda: _gate(GATE_BLOCK + "        !!str if: false\n"),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "alias-right-after-the-gate-block": (
        lambda: _with_anchor(_gate(GATE_BLOCK + "        env: *e\n")),
        lambda t: _gate_step(t)["env"] == {"A": "b"},
    ),
    "job-key-after-the-gate-block": (
        lambda: _gate(GATE_BLOCK + '    "needs": [backend]\n'),
        lambda t: yaml.safe_load(t)["jobs"][JOB]["needs"] == ["backend"],
    ),
    "step-key-after-a-dash-line-block": (
        lambda: _gate_variant(
            GATE_STEP + GATE_RUN,
            f'      - run: |\n          {G}\n        "if": false\n        name: Eval gate\n',
        ),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "quoted-run-key-with-a-block": (
        lambda: _gate(f'        "run": |\n          {G}\n'),
        lambda t: _gate_step(t)["run"] == G + "\n",
    ),
    "anchor-on-the-block-header": (
        lambda: _gate(f"        run: &c |\n          {G}\n"),
        lambda t: _gate_step(t)["run"] == G + "\n",
    ),
    "tagged-run-key-with-a-block": (
        lambda: _gate(f"        !!str run: |\n          {G}\n"),
        lambda t: _gate_step(t)["run"] == G + "\n",
    ),
    "complex-key-whose-key-is-a-block": (
        lambda: _gate("        ? |-\n          if\n        : false\n" + GATE_RUN),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "plain-name-ending-in-a-pipe": (
        lambda: _gate_variant(GATE_STEP, '      - name: Eval gate |\n        "if": false\n'),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "quoted-name-ending-in-a-pipe": (
        lambda: _gate_variant(GATE_STEP, '      - name: "Eval gate: |"\n        "if": false\n'),
        lambda t: _gate_step(t)["if"] is False,
    ),
    "run-ending-in-a-pipe": (
        lambda: _replace(_with_job(), LINT_STEP, '      - run: echo a |\n        "if": false\n'),
        lambda t: _frontend_step(t, "echo a |")["if"] is False,
    ),
    "pipe-in-a-comment": (
        lambda: _replace(_with_job(), LINT_STEP, '      - run: echo a # |\n        "if": false\n'),
        lambda t: _frontend_step(t, "echo a")["if"] is False,
    ),
    "empty-block-then-a-key-at-the-step-indent": (
        lambda: _replace(_with_job(), LINT_STEP, '      - run: |\n        "if": false\n'),
        lambda t: _frontend_step(t, "")["if"] is False,
    ),
    "top-quoted-defaults-after-a-top-block": (
        lambda: _ci_top(TOP_BLOCK + '"defaults":\n  run:\n    shell: sh\n'),
        lambda t: yaml.safe_load(t)["defaults"]["run"]["shell"] == "sh",
    ),
    "top-complex-defaults-after-a-top-block": (
        lambda: _ci_top(TOP_BLOCK + "? defaults\n:\n  run:\n    shell: sh\n"),
        lambda t: yaml.safe_load(t)["defaults"]["run"]["shell"] == "sh",
    ),
    "top-tagged-defaults-after-a-top-block": (
        lambda: _ci_top(TOP_BLOCK + "!!str defaults:\n  run:\n    shell: sh\n"),
        lambda t: yaml.safe_load(t)["defaults"]["run"]["shell"] == "sh",
    ),
}


@pytest.mark.parametrize("name", sorted(CI_CASES))
def test_a_key_at_a_block_boundary_in_ci_is_refused(tmp_path: Path, name: str) -> None:
    build, reads = CI_CASES[name]
    text = build()
    assert reads(text), f"PyYAML does not read {name} as the key"
    assert _new_problems(tmp_path, text), name


def _restore(new: str) -> str:
    return _replace(_restore_text(), SCRIPT_RUN, new)


def _script_step(text: str) -> dict:
    return yaml.safe_load(text)["jobs"]["restore"]["steps"][1]


RESTORE_CASES: dict[str, tuple[Callable[[], str], Callable[[str], bool]]] = {
    "quoted-if-after-the-script-block": (
        lambda: _restore(SCRIPT_BLOCK + '        "if": false\n'),
        lambda t: _script_step(t)["if"] is False,
    ),
    "quoted-shell-after-the-script-block": (
        lambda: _restore(SCRIPT_BLOCK + '        "shell": "true {0}"\n'),
        lambda t: _script_step(t)["shell"] == "true {0}",
    ),
    "complex-if-after-the-script-block": (
        lambda: _restore(SCRIPT_BLOCK + "        ? if\n        : false\n"),
        lambda t: _script_step(t)["if"] is False,
    ),
    "tagged-if-after-the-script-block": (
        lambda: _restore(SCRIPT_BLOCK + "        !!str if: false\n"),
        lambda t: _script_step(t)["if"] is False,
    ),
    "complex-key-whose-key-is-a-block": (
        lambda: _restore("        ? |-\n          if\n        : false\n" + SCRIPT_RUN),
        lambda t: _script_step(t)["if"] is False,
    ),
    "top-quoted-defaults-after-a-top-block": (
        lambda: _replace(
            _restore_text(),
            "\njobs:\n",
            "\n" + TOP_BLOCK + '"defaults":\n  run:\n    working-directory: .\n\njobs:\n',
        ),
        lambda t: yaml.safe_load(t)["defaults"]["run"]["working-directory"] == ".",
    ),
}


@pytest.mark.parametrize("name", sorted(RESTORE_CASES))
def test_a_key_at_a_block_boundary_in_the_restore_test_is_refused(
    tmp_path: Path, name: str
) -> None:
    build, reads = RESTORE_CASES[name]
    text = build()
    assert reads(text), f"PyYAML does not read {name} as the key"
    assert _restore_problems(tmp_path, text), name
