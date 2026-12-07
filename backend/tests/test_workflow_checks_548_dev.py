"""MKC-548 (lane H, development agent), red tests for ruling H-16-5 and the reader's edges.

H-16-5: G-17 reads the YAML structure, so no scalar value is read as keys, whether a block
scalar or a plain one-line value: `run: echo '{"a":1}'` is accepted like `run: ls *tmp`.

The other cases probe the reader where it keeps state across lines: a quoted scalar over
several lines (a fake `b: |` header or a fake `'b': 1` key inside it is text), a flow
mapping over several lines (a quoted key on a later line is still a key), a plain value
continued on a deeper line, a sequence entry that is a block scalar, and a single-quoted
value with a doubled quote. A tag is refused wherever it stands outside a scalar (fail
closed, H-16-2), on a value too. Each variant is read with PyYAML first.
"""

from pathlib import Path

import pytest
import yaml

from tests.test_workflow_checks_520 import JOB, _new_problems, _replace, _with_job

FRONTEND = "  frontend:\n"
LINT_STEP = "      - run: npm run lint\n"


def _frontend(text: str) -> dict:
    return yaml.safe_load(text)["jobs"]["frontend"]


def _step(new: str) -> str:
    return _replace(_with_job(), LINT_STEP, new + LINT_STEP)


def _job_key(new: str) -> str:
    return _replace(_with_job(), FRONTEND, FRONTEND + new)


# --- H-16-5: a plain one-line value is no key ------------------------------------------------


@pytest.mark.parametrize(
    "run",
    [
        "echo '{\"a\":1}'",
        'echo \'{"a":1,"b":[2]}\' | jq .',
        "python -c 'print([1, 2])'",
        "echo x ? y",
        "echo a &b *c !d",
    ],
)
def test_a_one_line_plain_run_is_no_key(tmp_path: Path, run: str) -> None:
    text = _step(f"      - run: {run}\n")
    assert {"run": run} in _frontend(text)["steps"]
    assert _new_problems(tmp_path, text) == []


def test_a_plain_value_continued_on_a_deeper_line_is_text(tmp_path: Path) -> None:
    text = _step("      - run: echo a\n          ? b *c &d\n")
    assert {"run": "echo a ? b *c &d"} in _frontend(text)["steps"]
    assert _new_problems(tmp_path, text) == []


# --- quoted scalars over several lines -------------------------------------------------------


def test_text_inside_a_quoted_value_over_several_lines_is_no_key(tmp_path: Path) -> None:
    text = _job_key("    env:\n      A: \"x\n        'b': 1 *c\n        ? d\"\n")
    assert _frontend(text)["env"]["A"].startswith("x 'b': 1")
    assert _new_problems(tmp_path, text) == []


def test_a_fake_block_header_inside_a_quoted_value_hides_no_key(tmp_path: Path) -> None:
    text = _step('      - name: "x\n          b: |"\n        "if": false\n        run: echo a\n')
    assert any(s.get("if") is False for s in _frontend(text)["steps"])
    assert _new_problems(tmp_path, text)


def test_a_doubled_single_quote_does_not_end_the_value(tmp_path: Path) -> None:
    text = _step("      - name: 'it''s: |'\n        'if': false\n        run: echo a\n")
    assert any(
        s.get("name") == "it's: |" and s.get("if") is False for s in _frontend(text)["steps"]
    )
    assert _new_problems(tmp_path, text)


def test_a_quoted_value_with_a_comma_and_a_bang_in_a_flow_mapping_is_accepted(
    tmp_path: Path,
) -> None:
    text = _job_key("    env: {A: \"${{ a, !b }}\", B: '*c, &d'}\n")
    assert _frontend(text)["env"] == {"A": "${{ a, !b }}", "B": "*c, &d"}
    assert _new_problems(tmp_path, text) == []


# --- flow collections over several lines -----------------------------------------------------


def test_a_quoted_key_on_a_later_line_of_a_flow_mapping_is_refused(tmp_path: Path) -> None:
    text = _job_key('    env: {\n      A: b,\n      "C": d }\n')
    assert _frontend(text)["env"] == {"A": "b", "C": "d"}
    assert _new_problems(tmp_path, text)


def test_an_alias_after_a_comma_in_a_flow_mapping_is_refused(tmp_path: Path) -> None:
    text = _job_key("    env: {A: &x b,\n      B: *x}\n")
    assert _frontend(text)["env"] == {"A": "b", "B": "b"}
    assert _new_problems(tmp_path, text)


def test_plain_text_in_a_flow_sequence_is_accepted(tmp_path: Path) -> None:
    text = _job_key("    env:\n      A: ${{ toJSON(fromJSON('[1, 2]')) }}\n")
    yaml.safe_load(text)
    assert _new_problems(tmp_path, text) == []


# --- block scalars in a sequence and with an indentation indicator ---------------------------


def test_a_key_after_a_block_scalar_sequence_entry_is_refused(tmp_path: Path) -> None:
    text = _job_key('    env:\n      A:\n        - |\n          "x": 1\n        - "y": 2\n')
    assert _frontend(text)["env"]["A"] == ['"x": 1\n', {"y": 2}]
    assert _new_problems(tmp_path, text)


def test_text_of_a_block_scalar_sequence_entry_is_accepted(tmp_path: Path) -> None:
    text = _job_key('    env:\n      A:\n        - |\n          "x": 1\n          ? y\n')
    assert _frontend(text)["env"]["A"] == ['"x": 1\n? y\n']
    assert _new_problems(tmp_path, text) == []


def test_a_block_with_an_indentation_indicator_is_read_as_text(tmp_path: Path) -> None:
    text = _step('      - run: |2\n            "a": 1\n          ls *tmp\n')
    assert {"run": '  "a": 1\nls *tmp\n'} in _frontend(text)["steps"]
    assert _new_problems(tmp_path, text) == []


def test_a_key_after_a_block_with_an_indentation_indicator_is_refused(tmp_path: Path) -> None:
    text = _step('      - run: |2\n          ls\n        "if": false\n')
    assert any(s.get("if") is False for s in _frontend(text)["steps"])
    assert _new_problems(tmp_path, text)


# --- H-16-2, fail closed: a tag outside a scalar -----------------------------------------------


def test_a_tag_on_a_value_is_refused(tmp_path: Path) -> None:
    text = _job_key("    env:\n      A: !!str b\n")
    assert _frontend(text)["env"] == {"A": "b"}
    assert _new_problems(tmp_path, text)


def test_a_tagged_quoted_key_is_refused(tmp_path: Path) -> None:
    text = _job_key('    env:\n      !!str "A": b\n')
    assert _frontend(text)["env"] == {"A": "b"}
    assert _new_problems(tmp_path, text)


# --- a plain value that starts on the line after its key, or goes on inside a flow -----------
# A stray quote on a continuation line is text. A reader that took that line as structure
# would open a quoted scalar there and close it on the next real quoted key, so it would never
# see that key (found after the first build; red first).

GATE_NAME = "      - name: Eval gate\n"


def test_a_quoted_key_after_a_next_line_plain_value_with_a_quote_is_refused(
    tmp_path: Path,
) -> None:
    text = _replace(
        _with_job(),
        GATE_NAME,
        "      - name:\n          Eval\n          'gate\n        'if': false\n",
    )
    steps = yaml.safe_load(text)["jobs"][JOB]["steps"]
    assert any(s.get("name") == "Eval 'gate" and s.get("if") is False for s in steps)
    assert _new_problems(tmp_path, text)


def test_a_top_level_quoted_key_after_a_next_line_plain_value_is_refused(tmp_path: Path) -> None:
    top = "env:\n  NOTE:\n    a\n    'b\n'defaults':\n  run:\n    shell: sh\n"
    text = _replace(_with_job(), "\njobs:\n", f"\n{top}\njobs:\n")
    assert yaml.safe_load(text)["defaults"] == {"run": {"shell": "sh"}}
    assert _new_problems(tmp_path, text)


def test_a_quoted_key_after_a_flow_plain_value_over_two_lines_is_refused(tmp_path: Path) -> None:
    text = _job_key("    env: {A: b\n      'c}\n    'if': false\n")
    assert _frontend(text)["env"] == {"A": "b 'c"} and _frontend(text)["if"] is False
    assert _new_problems(tmp_path, text)


def test_a_next_line_plain_value_with_key_like_text_is_accepted(tmp_path: Path) -> None:
    text = _job_key("    env:\n      A:\n        b\n        ? c *d &e !f\n")
    assert _frontend(text)["env"] == {"A": "b ? c *d &e !f"}
    assert _new_problems(tmp_path, text) == []


def test_a_flow_plain_value_over_two_lines_is_accepted(tmp_path: Path) -> None:
    text = _job_key("    env: {A: b\n      *c 'd}\n")
    assert _frontend(text)["env"] == {"A": "b *c 'd"}
    assert _new_problems(tmp_path, text) == []
