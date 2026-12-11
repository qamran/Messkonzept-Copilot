"""MKC-667 P3 and P4 items 1-2 (issue #667; the prompt critique of 10.12.2026 and the Fable
rulings 319 and 320): the extraction system prompt states where each draft field comes from,
it has a real version, and the tool texts say when to call `extract_tables`.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-v-next.md`):

- `default_prompt("extract_system").version == "extract_system.v2"` (today `_code` hard-codes
  `.v1`); `mkc.harness.prompts.PROMPT_VERSION == "extract_system.v2"`.
- The field rules are a **fixed** (non-editable) part of the prompt, after `SYSTEM_RULES`.
  `SYSTEM_TASK` stays the one editable part, and `SYSTEM_TASK + SYSTEM_RULES` stays byte for
  byte as before (the injection rule of E5 does not move; `test_prompt_defaults.py`).
- `SYSTEM_PROMPT` (the file default the checkpoint resume uses) is the whole default text, so
  it holds the field rules too; the item loop sends that text as its system message.
- The rule lines: the rulings' texts where they differ from the critique (decision 319's
  `operator`/`source` line, decision 320's `meters[].types`, diagram-label and `formulas`
  lines), the critique's P3 for the rest. Pinned as key sentences with whitespace
  normalised; the Δ glyph is never pinned (U+0394 and U+2206 both occur).
- P4.1: `MeterType.band`'s description gives a printed kVA band (`'bis 30 kVA'`), in the
  model and in the exported schema file. MKC-655 already made it so: a guard, green.
- P4.2: the `extract_tables` tool text says to call it with meter_tech to fill
  `meters[].types`, and to use only the rows that name this concept.
"""

import json
from typing import Any

import pytest

from mkc.models.prompt_catalog import default_prompt

V1_SENT = "d59c8a836258d40d0626057ff5435384e66e53dd464f4930fd9109635d18a8a9"
"""sha256 of `SYSTEM_TASK + SYSTEM_RULES` as sent before MKC-595.14 (`test_prompt_defaults`)."""

FIELD_RULES = [
    # decision 319 (ruling 1, the prompt line)
    "`operator`: the item task's `operator_id`, as given.",
    "`source.page`: the task's page.",
    "Do not write `source.document`: the harness sets it.",
    # P3 (the critique)
    "How to fill the draft:",
    "Copy every footnote entry whole and unchanged; add none, drop none, change no marker.",
    "`meters` and `components`: as read_diagram returns them.",
    "Write each meter label once.",
    "A code taken from validate_draft's candidates is `inferred`, with its rationale;"
    " never `stated`.",
    "Call validate_draft before save_draft. Fix every error it names.",
    "On the warning `band_not_printed`, remove that band.",
    # decision 320 (ruling 2, the extractor lines)
    "`meters[].types`: only from the extract_tables meter_tech rows that name this concept.",
    "Use the row of the table whose heading names the meter",
    "Write one entry per cell: `band` is the row's band for that cell (`bands`), `type` is the"
    " cell, both exactly as extract_tables returns them.",
    "never write a band or a type from memory.",
    "is the meter's type, already in the meter table. Do not record it from the diagram: not as"
    " a meter, not as a component, not as a formula, not as a type.",
    "`formulas`: only what extract_text returns. A formula is a printed calculation with `=`."
    " If extract_text returns none, write `[]`.",
]


def _flat(text: str) -> str:
    return " ".join(text.split())


def _sha(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- P3: the version ----------------------------------------------------------------------


def test_the_extraction_system_prompt_has_a_real_version() -> None:
    from mkc.harness import prompts

    assert default_prompt("extract_system").version == "extract_system.v2"
    assert getattr(prompts, "PROMPT_VERSION", None) == "extract_system.v2"


# --- P3: the field rules ------------------------------------------------------------------


@pytest.mark.parametrize("rule", FIELD_RULES)
def test_the_system_prompt_holds_the_field_rule(rule: str) -> None:
    assert _flat(rule) in _flat(default_prompt("extract_system").text)


def test_the_field_rules_are_a_fixed_part_after_the_old_rules() -> None:
    from mkc.harness.prompts import SYSTEM_RULES, SYSTEM_TASK

    prompt = default_prompt("extract_system")
    assert _sha(SYSTEM_TASK + SYSTEM_RULES) == V1_SENT, "the task and the data rule stay as sent"
    assert prompt.text.startswith(SYSTEM_TASK + SYSTEM_RULES)
    editable = [p for p in prompt.parts if p.editable]
    assert [p.text for p in editable] == [SYSTEM_TASK], "the task stays the one editable part"
    fixed = _flat(" ".join(p.text for p in prompt.parts if not p.editable))
    assert _flat("How to fill the draft:") in fixed
    assert _flat(FIELD_RULES[2]) in fixed


def test_the_file_default_constant_is_the_whole_prompt() -> None:
    from mkc.harness.prompts import SYSTEM_PROMPT

    assert default_prompt("extract_system").text == SYSTEM_PROMPT
    assert _flat("How to fill the draft:") in _flat(SYSTEM_PROMPT)


def test_the_item_loop_sends_the_field_rules(engine: Any) -> None:
    """Scripted model through the real loop: the system message it is sent holds the rules."""
    from tests.harness.test_loop import SAVE, Tools, start
    from tests.harness.test_resume import go
    from tests.models.fakes import ai, fake

    _, (item_id,) = start(engine)
    model = fake(ai(tool_calls=[SAVE]), ai("done"))
    go(engine, item_id, model, Tools())
    system = model.seen[0][0]
    assert system.type == "system"
    text = _flat(str(system.content))
    for rule in FIELD_RULES:
        assert _flat(rule) in text, rule


# --- P4 item 1: the band example (guard: MKC-655 made it so) -------------------------------


def test_the_band_example_is_a_printed_kva_band() -> None:
    from mkc.extraction.draft import SCHEMA_FILE, MeterType

    description = MeterType.model_fields["band"].description or ""
    assert "'bis 30 kVA'" in description and "kW'" not in description
    exported = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    assert exported["$defs"]["MeterType"]["properties"]["band"]["description"] == description


# --- P4 item 2: when to call extract_tables -----------------------------------------------


def test_the_extract_tables_text_says_when_to_call_it() -> None:
    from mkc.harness.registry import default_registry

    tools = {t.name: t for t in default_registry().for_context("item")}
    text = _flat(tools["extract_tables"].description)
    assert "Call it with meter_tech to fill `meters[].types`" in text
    assert "use only the rows that name this concept" in text
