"""MKC-548 (lane H, rulings H-16-1 and H-16-2), red tests: G-17 reads the YAML structure.

Scope 1 (H-16-1): G-17 (decisions 249 (5) and 250 (4)) refuses a quoted key, a `? ` key line
and an anchor or alias anywhere in `ci.yml` and `restore-test.yml`. It also refused ordinary
shell text inside a `run:` script (the round 3 review of PR #539, note 1): a JSON payload, a
Python dict, a block line that starts with `"a": 1` or `? `, a glob such as `ls *tmp`. Text
inside a block scalar (`run: |`, `run: >`, any `key: |` value) is no YAML key, so it is
accepted, in any job and in both files. Every form G-17 refuses outside a block scalar stays
refused (`test_workflow_checks_548_refuse.py`, `test_workflow_checks_548_boundary.py`).

Scope 2 (H-16-2): a tagged key (`!!str needs: [backend]`, a top-level `!!str defaults:`)
is the same key to YAML. No live GitHub test is possible, so the check fails closed: a tag on
any mapping key outside a block scalar is refused in both files. A `!` in a value
(`!=`, `${{ !cancelled() }}`) or inside a block scalar is no tag on a key.

Each variant asserts its anchor is in the head's text and that PyYAML reads it as the
workflow it looks like, then runs `check_workflows.problems()` on a tmp copy of `.github/`.
An accepted variant must add no problem at all (not only none naming `'eval-gate'`).
"""

from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from tests.test_workflow_checks_520 import (
    GATE_RUN,
    JOB,
    SCRIPT_RUN,
    _new_problems,
    _replace,
    _restore_problems,
    _restore_text,
    _with_job,
)

FRONTEND = "  frontend:\n"
LINT_STEP = "      - run: npm run lint\n"
GATE_STEP = "      - name: Eval gate\n"
CLEANUP_RUN = '        run: rm -rf "$MKC_RESTORE_DIR"\n'
JOB_TIMEOUT = "    timeout-minutes: 20\n"
GATE_HEAD = f"  {JOB}:\n"

# Ordinary shell text that hits a G-17 pattern when read as YAML keys. None of it names a
# word another rule looks for (`shell`, the gate command, `--live`, `continue-on-error`,
# `secrets.`, `uses:`, `paths:`), so a refusal can only come from G-17 or the tag rule.
SHELL_TEXT = {
    "json-payload": ["curl -sS -d '{\"a\": 1}' http://127.0.0.1:9/x"],
    "python-dict": ["python -c \"print({'a': 1})\""],
    "heredoc-json-key-line": ["cat > x.json <<'J'", "{", '"a": 1', "}", "J"],
    "heredoc-single-quoted-key-line": ["cat <<'E'", "'a': 1", "E"],
    "heredoc-dash-quoted-key-line": ["cat <<'E'", '- "x": 1', "E"],
    "question-mark-line": ["cat <<'E'", "? true", "E"],
    "dash-question-mark-line": ["cat <<'E'", "- ? x", "E"],
    "glob": ["ls *tmp"],
    "glob-in-case": ['case "$x" in', "  *abc) echo y ;;", "esac"],
    "jq-filter": ["echo '{}' | jq '{\"a\": .b}'"],
    "json-after-comma": ['echo \'{"a":1,"b":2}\''],
    "tag-like-line": ["cat <<'E'", "!!str a: b", "E"],
    "negations": ["if ! grep -q x README.md; then echo none; fi", "[ ! -f x ] || echo y"],
}


def _block(header: str, lines: list[str], indent: int) -> str:
    return header + "".join(" " * indent + line + "\n" for line in lines)


def _ci_step(lines: list[str], style: str = "|") -> str:
    """A new step in the `frontend` job whose `run:` is a block scalar holding `lines`."""
    step = _block(f"      - run: {style}\n", lines, 10)
    return _replace(_with_job(), LINT_STEP, step + LINT_STEP)


def _gate_job_step(lines: list[str], style: str = "|-") -> str:
    """A new step in the gate job, before the gate step, with a block scalar `run:`."""
    step = _block(f"      - name: Prepare\n        run: {style}\n", lines, 10)
    return _replace(_with_job(), GATE_STEP, step + GATE_STEP)


def _env_value(lines: list[str]) -> str:
    """A block scalar that is no `run:`: a job-level `env:` value of `frontend`."""
    env = _block("    env:\n      PAYLOAD: |\n", lines, 8)
    return _replace(_with_job(), FRONTEND, FRONTEND + env)


def _restore_cleanup(lines: list[str]) -> str:
    """The restore test's clean-up step as a block that still removes the download."""
    block = _block("        run: |\n", ['rm -rf "$MKC_RESTORE_DIR"', *lines], 10)
    return _replace(_restore_text(), CLEANUP_RUN, block)


def _runs(text: str) -> list[str]:
    """Every step's `run:` value in every job, as PyYAML reads it."""
    jobs = yaml.safe_load(text)["jobs"].values()
    return [step["run"] for job in jobs for step in job.get("steps", []) if "run" in step]


def _assert_block_holds(text: str, lines: list[str]) -> None:
    values = _runs(text)
    jobs = yaml.safe_load(text)["jobs"].values()
    values += [v for job in jobs for v in (job.get("env") or {}).values() if isinstance(v, str)]
    assert any(all(line.strip() in value for line in lines) for value in values), (
        "PyYAML does not read the lines as one block scalar's text"
    )


# --- scope 1: ordinary shell text inside a block scalar is accepted -------------------------

PLACES: dict[str, Callable[[list[str]], str]] = {
    "ci-other-job-run": _ci_step,
    "ci-gate-job-other-step-run": _gate_job_step,
    "ci-env-block-value": _env_value,
}


@pytest.mark.parametrize("name", sorted(SHELL_TEXT))
@pytest.mark.parametrize("place", sorted(PLACES))
def test_shell_text_inside_a_block_scalar_in_ci_is_accepted(
    tmp_path: Path, place: str, name: str
) -> None:
    lines = SHELL_TEXT[name]
    text = PLACES[place](lines)
    _assert_block_holds(text, lines)
    assert _new_problems(tmp_path, text) == []


@pytest.mark.parametrize("name", sorted(SHELL_TEXT))
def test_shell_text_inside_a_block_scalar_in_the_restore_test_is_accepted(
    tmp_path: Path, name: str
) -> None:
    lines = SHELL_TEXT[name]
    text = _restore_cleanup(lines)
    _assert_block_holds(text, lines)
    assert _restore_problems(tmp_path, text) == []


@pytest.mark.parametrize("style", ["|", "|-", "|+", ">", ">-", "| # a comment"])
def test_every_block_scalar_style_is_read_as_text(tmp_path: Path, style: str) -> None:
    lines = [line for name in sorted(SHELL_TEXT) for line in SHELL_TEXT[name]]
    text = _ci_step(lines, style)
    yaml.safe_load(text)
    assert _new_problems(tmp_path, text) == []


def test_a_blank_line_inside_the_block_does_not_end_it(tmp_path: Path) -> None:
    lines = ["cat > x.json <<'J'", "{", "", '"a": 1', "", "? b", "}", "J", "", "ls *tmp"]
    text = _ci_step(lines)
    _assert_block_holds(text, [line for line in lines if line])
    assert _new_problems(tmp_path, text) == []


def test_a_one_line_plain_run_with_a_glob_is_accepted(tmp_path: Path) -> None:
    """The reviewer's own probe: `run: ls *tmp` on one line (a plain scalar, valid YAML).

    `*tmp` after a word is no alias (an alias is a whole node). Kept apart from the block
    cases: H-16-1 names block scalars; see the lane file if the ruling keeps this refused.
    """
    text = _replace(_with_job(), LINT_STEP, "      - run: ls *tmp\n" + LINT_STEP)
    assert "ls *tmp" in _runs(text)
    assert _new_problems(tmp_path, text) == []


# --- scope 2: a tag on a mapping key is refused (fail closed) -------------------------------


def _top(text: str, block: str) -> str:
    return _replace(text, "\njobs:\n", f"\n{block}\njobs:\n")


def _gate_step_key(line: str) -> str:
    return _replace(_with_job(), GATE_RUN, line + GATE_RUN)


CI_TAGS: dict[str, tuple[Callable[[], str], Callable[[dict], bool]]] = {
    "gate-job-needs": (
        lambda: _replace(_with_job(), GATE_HEAD, GATE_HEAD + "    !!str needs: [backend]\n"),
        lambda d: d["jobs"][JOB]["needs"] == ["backend"],
    ),
    "gate-job-needs-verbatim-tag": (
        lambda: _replace(
            _with_job(), GATE_HEAD, GATE_HEAD + "    !<tag:yaml.org,2002:str> needs: [backend]\n"
        ),
        lambda d: d["jobs"][JOB]["needs"] == ["backend"],
    ),
    "gate-job-needs-bare-tag": (
        lambda: _replace(_with_job(), GATE_HEAD, GATE_HEAD + "    ! needs: [backend]\n"),
        lambda d: d["jobs"][JOB]["needs"] == ["backend"],
    ),
    "gate-job-if": (
        lambda: _replace(_with_job(), GATE_HEAD, GATE_HEAD + "    !!str if: false\n"),
        lambda d: d["jobs"][JOB]["if"] is False,
    ),
    "gate-step-if": (
        lambda: _gate_step_key("        !!str if: false\n"),
        lambda d: any(s.get("if") is False for s in d["jobs"][JOB]["steps"]),
    ),
    "top-defaults": (
        lambda: _top(_with_job(), "!!str defaults:\n  run:\n    shell: sh\n"),
        lambda d: d["defaults"]["run"]["shell"] == "sh",
    ),
    "other-job-key": (
        lambda: _replace(_with_job(), FRONTEND, FRONTEND + "    env:\n      !!str X: y\n"),
        lambda d: d["jobs"]["frontend"]["env"] == {"X": "y"},
    ),
    "after-a-dash": (
        lambda: _replace(_with_job(), LINT_STEP, "      - !!str run: echo a\n" + LINT_STEP),
        lambda d: {"run": "echo a"} in d["jobs"]["frontend"]["steps"],
    ),
    "in-a-flow-mapping": (
        lambda: _replace(_with_job(), FRONTEND, FRONTEND + "    env: {A: b, !!str C: d}\n"),
        lambda d: d["jobs"]["frontend"]["env"] == {"A": "b", "C": "d"},
    ),
}


@pytest.mark.parametrize("name", sorted(CI_TAGS))
def test_a_tagged_key_in_ci_is_refused(tmp_path: Path, name: str) -> None:
    build, reads = CI_TAGS[name]
    text = build()
    assert reads(yaml.safe_load(text)), f"PyYAML does not read {name} as the key"
    assert [p for p in _new_problems(tmp_path, text) if "ci.yml" in p], name


def test_a_local_tag_on_a_key_is_refused(tmp_path: Path) -> None:
    """`!x needs:`: PyYAML's safe loader has no constructor for it; GitHub's reading is
    unknown, so it fails closed like `!!str`."""
    text = _replace(_with_job(), GATE_HEAD, GATE_HEAD + "    !x needs: [backend]\n")
    assert yaml.compose(text) is not None
    assert [p for p in _new_problems(tmp_path, text) if "ci.yml" in p]


RESTORE_TAGS: dict[str, tuple[Callable[[], str], Callable[[dict], bool]]] = {
    "job-key": (
        lambda: _replace(_restore_text(), JOB_TIMEOUT, "    !!str timeout-minutes: 20\n"),
        lambda d: d["jobs"]["restore"]["timeout-minutes"] == 20,
    ),
    "script-step-if": (
        lambda: _replace(_restore_text(), SCRIPT_RUN, "        !!str if: false\n" + SCRIPT_RUN),
        lambda d: d["jobs"]["restore"]["steps"][1]["if"] is False,
    ),
    "top-defaults": (
        lambda: _top(_restore_text(), "!!str defaults:\n  run:\n    working-directory: .\n"),
        lambda d: d["defaults"]["run"]["working-directory"] == ".",
    ),
}


@pytest.mark.parametrize("name", sorted(RESTORE_TAGS))
def test_a_tagged_key_in_the_restore_test_is_refused(tmp_path: Path, name: str) -> None:
    build, reads = RESTORE_TAGS[name]
    text = build()
    assert reads(yaml.safe_load(text)), f"PyYAML does not read {name} as the key"
    assert _restore_problems(tmp_path, text), name


@pytest.mark.parametrize(
    "line",
    [
        "        !!str shell: 'true {0}'\n",
        "        !!str continue-on-error: true\n",
    ],
)
def test_a_tagged_key_another_rule_reads_stays_refused(tmp_path: Path, line: str) -> None:
    text = _replace(_restore_text(), SCRIPT_RUN, line + SCRIPT_RUN)
    yaml.safe_load(text)
    assert _restore_problems(tmp_path, text)


@pytest.mark.parametrize(
    "extra",
    [
        "    if: ${{ !cancelled() }}\n",
        "    if: github.ref != 'refs/heads/x'\n",
        "    env:\n      A: '!!str b'\n",
    ],
)
def test_a_bang_that_is_no_tag_on_a_key_is_accepted(tmp_path: Path, extra: str) -> None:
    text = _replace(_with_job(), FRONTEND, FRONTEND + extra)
    yaml.safe_load(text)
    assert _new_problems(tmp_path, text) == []


# --- guards: what G-17 accepts outside block scalars today stays accepted ---------------------


@pytest.mark.parametrize(
    "run",
    ["echo a && echo b", "ls 2>&1", "ls &> out.txt", "sleep 1 &", "ls *.py", "ls src/*.py **/x"],
)
def test_a_one_line_run_g17_accepts_today_stays_accepted(tmp_path: Path, run: str) -> None:
    text = _replace(_with_job(), LINT_STEP, f"      - run: {run}\n" + LINT_STEP)
    assert run in _runs(text)
    assert _new_problems(tmp_path, text) == []


@pytest.mark.parametrize(
    "extra",
    [
        "    if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}\n",
        "    env:\n      A: ${{ 2 * 3 }}\n",
        '    env:\n      A: "x: y"\n',
        '    strategy:\n      matrix:\n        os: ["a", "b"]\n',
        "    env: {A: \"x: y\", B: 'c'}\n",
    ],
)
def test_flow_and_expression_text_g17_accepts_today_stays_accepted(
    tmp_path: Path, extra: str
) -> None:
    text = _replace(_with_job(), FRONTEND, FRONTEND + extra)
    yaml.safe_load(text)
    assert _new_problems(tmp_path, text) == []
