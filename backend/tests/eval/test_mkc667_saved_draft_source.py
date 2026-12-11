"""MKC-667, decision 319 (issue #667; the Fable ruling 1, rule 3): where the eval runner reads
a model's saved draft from its turns (`mkc.eval.runner._saved_draft`, E1's path for an
edited item), the draft carries the item's document hash, whatever the model sent.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-v-next.md`):
`_saved_draft(turns, document_hash) -> dict | None`. The draft of the item's last successful
`save_draft` call, with `source.document == document_hash` and the model's `source.page`
kept; None when no save succeeded. `e1_report` passes the item's `document_hash`.

Not every eval draft goes through here: E6's extraction arm (`e6.harness_extract`) reads the
stored `draft` rows, which `save_draft` stamps (`tests/harness/test_mkc667_source_document.py`).
"""

from typing import Any

import pytest

from mkc.eval.runner import _saved_draft
from tests.extraction.drafts import valid_draft

ITEM_DOCUMENT = "sha256:" + "4e12c90f" * 8


def _turn(call_id: str, source: dict[str, Any], ok: bool = True) -> dict[str, Any]:
    body = valid_draft() | {"source": source}
    call = {"id": call_id, "name": "save_draft", "args": {"draft": body}}
    result = {"tool_call_id": call_id, "name": "save_draft", "result": {"ok": ok}}
    return {"assistant": {"tool_calls": [call]}, "tool_results": [result]}


@pytest.mark.parametrize(
    "source",
    [{"page": 14}, {"document": "dummy", "page": 14}, {"document": "unknown", "page": 14}],
    ids=["missing", "dummy", "unknown"],
)
def test_the_saved_draft_carries_the_items_document_hash(source: dict[str, Any]) -> None:
    saved = _saved_draft([_turn("a", source)], ITEM_DOCUMENT)
    assert saved is not None
    assert saved["source"] == {"document": ITEM_DOCUMENT, "page": 14}


def test_the_last_successful_save_is_the_one_read() -> None:
    turns = [_turn("a", {"page": 3}), _turn("b", {"page": 14}), _turn("c", {"page": 9}, ok=False)]
    saved = _saved_draft(turns, ITEM_DOCUMENT)
    assert saved is not None and saved["source"] == {"document": ITEM_DOCUMENT, "page": 14}


def test_no_successful_save_reads_none() -> None:
    assert _saved_draft([_turn("a", {"page": 3}, ok=False)], ITEM_DOCUMENT) is None
