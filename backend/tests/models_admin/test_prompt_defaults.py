"""MKC-595.14 (issue #609), coordinator ruling 3: cutting the prompts into fixed and editable
parts changes no byte the model is sent while no override exists, so the replay recordings
still match.

The hashes are the sha256 of each Python-constant prompt as sent before MKC-595.14 (taken
from the constants at 86287305). A file prompt's parts are its own file's sections.
"""

import hashlib

import pytest

from mkc.extraction.diagram import load_prompt
from mkc.models.prompt_catalog import CATALOG, INSTRUCTION, SYSTEM, default_prompt

EXTRACT_SYSTEM_V1 = "d59c8a836258d40d0626057ff5435384e66e53dd464f4930fd9109635d18a8a9"
"""`extract_system` before MKC-667: v2 adds the field rules as a fixed part after these."""
SENT_BEFORE = {
    "facts": "42fea8b823beb221229fbfd6176808e90b6f95223f8c77001a98b33e2ba04c23",
    "decide": "603ecd65d235d8e9cabc5ed1138d8a5681a0e5b697cbec49a131c006e65a43f9",
    "rule_draft": "9ec60ce58ed19a8378de5669295fc5e7b521ea44ea5a261d0221a00f8f6b82bf",
    "rule_check": "8ace53a92d9ca0f4fcc14fc915ea238a88ce9b44927a850513f7afad4f464959",
}
VISION_SYSTEM = "ae6466b8aba9454d5ba068b36250928f1bb13911eaaa36ca3046e866e3ca4c7e"
VISION_USER = "92a42dc5993b2dfd436a8d634bb81c0fd2176101c5ef9475609a16d08a0c638a"
IDS = [p.prompt_id for p in CATALOG]


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("prompt_id", sorted(SENT_BEFORE))
def test_a_python_prompt_joined_is_the_text_sent_before(prompt_id: str) -> None:
    assert _sha(default_prompt(prompt_id).text) == SENT_BEFORE[prompt_id]


def test_extract_system_v2_keeps_the_v1_task_and_rules_byte_for_byte() -> None:
    """MKC-667: `extract_system.v2` sends new field rules, so its whole text no longer has the
    hash sent before; the task and the data rule it starts with still do."""
    from mkc.harness.prompts import SYSTEM_RULES, SYSTEM_TASK

    assert _sha(SYSTEM_TASK + SYSTEM_RULES) == EXTRACT_SYSTEM_V1
    assert default_prompt("extract_system").text.startswith(SYSTEM_TASK + SYSTEM_RULES)


def test_the_vision_check_messages_are_the_ones_sent_before() -> None:
    prompt = default_prompt("vision_check")
    assert _sha(prompt.part("System")) == VISION_SYSTEM
    assert _sha(prompt.part("Task") + "\n\n" + prompt.part("Schema")) == VISION_USER


@pytest.mark.parametrize("prompt_id", IDS)
def test_a_file_prompt_is_its_files_two_sections(prompt_id: str) -> None:
    prompt = default_prompt(prompt_id)
    if not prompt.source.startswith("backend/prompts/"):
        pytest.skip("a Python-constant prompt")
    sections = load_prompt(prompt.version)
    assert prompt.part(SYSTEM) == sections.system
    assert prompt.part(INSTRUCTION) == sections.instruction


@pytest.mark.parametrize("prompt_id", IDS)
def test_each_prompt_has_exactly_one_editable_part(prompt_id: str) -> None:
    assert sum(p.editable for p in default_prompt(prompt_id).parts) == 1
