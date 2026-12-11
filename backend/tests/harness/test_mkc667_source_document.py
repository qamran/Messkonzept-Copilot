"""MKC-667, decision 319 (issue #667; the Fable ruling 1 of 10.12.2026): the harness writes
`source.document`; the model does not.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-v-next.md`):

- The model-facing schema of `save_draft` (`SaveDraftArgs.model_json_schema()`) has a
  `draft.source` with `page` only: no `document`. A `source.document` a model still sends is
  dropped, not refused: the call is `ok`.
- `MesskonzeptDraft` (the stored body) is unchanged: `Source.document` stays required, its
  description `"the document hash; set by the harness, never by the model"`.
- Every save path stores the item's document hash (`ToolEnv.document_hash`) as the body's
  `source.document`, whatever the model sent (missing, `"dummy"` or another hash), and keeps
  `source.page`: the real `save_draft` (`make_save_draft`, the `draft` row) and the baseline's
  keyless `save_draft` (`make_memory_save_draft`, `RunMemory.approvals[-1]["body"]`). Both are
  reached through `default_registry(...).execute`, as the loop calls them.

The other save paths are pinned beside their own fixtures: `validate_draft`
(`tests/extraction/test_mkc667_validate_source.py`), the queue edit
(`tests/review/test_mkc667_edit_source.py`) and the eval runner's `_saved_draft`
(`tests/eval/test_mkc667_saved_draft_source.py`).
"""

from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import sessionmaker

from mkc.harness.registry import SaveDraftArgs, default_registry
from mkc.harness.tools import ToolEnv, ToolRegistry
from mkc.models.types import ToolCall
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import start

ITEM_DOCUMENT = "sha256:" + "4e12c90f" * 8
"""The item's document hash: what the harness stamps."""

SENT = {
    "missing": {"page": 14},
    "dummy": {"document": "dummy", "page": 14},
    "other-hash": {"document": "sha256:" + "0" * 64, "page": 14},
}
"""What a model sends as `source`: nothing, an invented value, a wrong hash."""


def _body(source: dict[str, Any]) -> dict[str, Any]:
    return valid_draft() | {"source": dict(source)}


def _save(registry: ToolRegistry, env: ToolEnv, body: dict[str, Any]) -> Any:
    return registry.execute(ToolCall(id="s", name="save_draft", args={"draft": body}), "item", env)


def _resolve(schema: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    """Follow `$ref` (and a one-entry `allOf`/`anyOf`) to the node's object schema."""
    while True:
        if "$ref" in node:
            node = schema["$defs"][node["$ref"].rsplit("/", 1)[-1]]
        elif len(node.get("allOf", [])) == 1:
            node = node["allOf"][0]
        else:
            return node


# --- the model-facing schema ---------------------------------------------------------------


def test_the_save_draft_schema_has_no_source_document() -> None:
    schema = SaveDraftArgs.model_json_schema()
    draft = _resolve(schema, schema["properties"]["draft"])
    source = _resolve(schema, draft["properties"]["source"])
    assert set(source["properties"]) == {"page"}, source
    assert "document" not in source.get("required", [])


@pytest.mark.parametrize("sent", list(SENT), ids=list(SENT))
def test_a_model_sent_source_document_is_dropped_not_refused(sent: str) -> None:
    args = SaveDraftArgs.model_validate({"draft": _body(SENT[sent])})
    dumped = args.model_dump(mode="json")["draft"]["source"]
    assert dumped.get("page") == 14
    assert "document" not in dumped or dumped["document"] is None


def test_the_stored_draft_model_still_requires_the_document() -> None:
    from mkc.extraction.draft import MesskonzeptDraft, Source

    field = Source.model_fields["document"]
    assert field.is_required()
    assert field.description == "the document hash; set by the harness, never by the model"
    assert MesskonzeptDraft.model_fields["source"].annotation is Source


# --- save_draft (the draft row) -------------------------------------------------------------


def _stored_bodies(engine: Engine) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        return [row[0] for row in conn.execute(text("select body from draft order by id"))]


@pytest.mark.parametrize("sent", list(SENT), ids=list(SENT))
def test_save_draft_stores_the_items_document_hash(engine: Engine, sent: str) -> None:
    run_id, (item_id,) = start(engine)
    registry = default_registry(sessions=sessionmaker(engine))
    result = _save(registry, ToolEnv(run_id, item_id, ITEM_DOCUMENT, "3.2"), _body(SENT[sent]))
    assert result.ok, result
    [body] = _stored_bodies(engine)
    assert body["source"] == {"document": ITEM_DOCUMENT, "page": 14}


# --- the baseline's keyless save_draft ------------------------------------------------------


@pytest.mark.parametrize("sent", list(SENT), ids=list(SENT))
def test_the_baseline_save_draft_stores_the_items_document_hash(sent: str) -> None:
    from mkc.harness.baseline import RunMemory

    memory = RunMemory(run_id=1)
    registry = default_registry(approvals=memory)
    result = _save(registry, ToolEnv(1, 2, ITEM_DOCUMENT, "3.2"), _body(SENT[sent]))
    assert result.ok, result
    assert memory.approvals[-1]["body"]["source"] == {"document": ITEM_DOCUMENT, "page": 14}
