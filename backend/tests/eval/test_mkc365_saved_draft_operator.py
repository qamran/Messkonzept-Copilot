"""MKC-365.2, decision 327: where the eval runner reads a model's saved draft from its turns
(`mkc.eval.runner._saved_draft`), the draft carries the item's operator, as `save_draft`
stores it. E1 does not score `operator` (`mkc.eval.metrics.FIELDS`), so no E1 number moves.

Pinned interface (lane E, 11.12.2026): `_saved_draft(turns, document_hash, operator=None)`;
with an `operator`, the draft's `operator` is that id; without one, as the model sent it.
`e1_report` passes `item_operator(session, item.document_hash, item.task)`.
"""

from typing import Any

from mkc.eval.metrics import FIELDS
from mkc.eval.runner import _saved_draft
from tests.extraction.drafts import valid_draft

ITEM_DOCUMENT = "sha256:" + "4e12c90f" * 8


def _turn() -> dict[str, Any]:
    body = valid_draft() | {"operator": "Stromnetz Berlin", "source": {"page": 14}}
    call = {"id": "a", "name": "save_draft", "args": {"draft": body}}
    result = {"tool_call_id": "a", "name": "save_draft", "result": {"ok": True}}
    return {"assistant": {"tool_calls": [call]}, "tool_results": [result]}


def test_the_saved_draft_carries_the_items_operator() -> None:
    saved = _saved_draft([_turn()], ITEM_DOCUMENT, operator="stromnetz-berlin")
    assert saved is not None
    assert saved["operator"] == "stromnetz-berlin"
    assert saved["source"] == {"document": ITEM_DOCUMENT, "page": 14}


def test_without_an_operator_the_sent_one_stays() -> None:
    saved = _saved_draft([_turn()], ITEM_DOCUMENT)
    assert saved is not None and saved["operator"] == "Stromnetz Berlin"


def test_e1_does_not_score_the_operator() -> None:
    assert "operator" not in FIELDS
