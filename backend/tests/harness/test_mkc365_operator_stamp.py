"""MKC-365.2, decision 327 (the ruling of 11.12.2026 on product finding 1): the harness writes a
draft's `operator`, wherever it writes `source.document` (decision 319's places).

Pinned interface (lane E, 11.12.2026):

- `stamp_source(body, document_hash, operator=None)`: with an `operator`, the copy's
  `operator` is that id, whatever the model wrote; without one, `operator` stays as sent.
- `item_operator(session, document_hash, task) -> str | None`: the operator of the document
  row with that hash (the newest), else the item task's `operator_id`, else None.
- The real `save_draft` and the baseline's keyless `save_draft` store the item's operator.
  The baseline's memory reads it once, in `RunMemory.load` (`RunMemory.operators`, by item id).
- The model-facing schema and the prompts do not change (the replay recordings still hit):
  `SaveDraftArgs` still has `operator`, as before.

The other places are pinned beside their own fixtures: the queue edit
(`tests/review/test_mkc365_edit_operator.py`), `validate_draft`
(`tests/extraction/test_mkc365_validate_operator.py`) and the eval runner's `_saved_draft`
(`tests/eval/test_mkc365_saved_draft_operator.py`).
"""

import uuid
from typing import Any

from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import SourceDocument
from mkc.harness.drafts import item_operator, stamp_source
from mkc.harness.registry import SaveDraftArgs, default_registry
from mkc.harness.tools import ToolEnv, ToolRegistry
from mkc.models.types import ToolCall
from tests.extraction.diagrams import BERLIN, add_document, add_item, add_run
from tests.extraction.drafts import valid_draft

WRONG = "Stromnetz Berlin"
"""The spelling four approved Berlin records hold: the title, not the operator id."""

ORPHAN = "sha256:" + "5a" * 32
"""A document hash with no `source_document` row."""


def _body() -> dict[str, Any]:
    return valid_draft() | {"operator": WRONG}


def _save(registry: ToolRegistry, env: ToolEnv) -> Any:
    call = ToolCall(id="s", name="save_draft", args={"draft": _body()})
    return registry.execute(call, "item", env)


def _item(engine: Engine, digest: str | None, task_operator: str) -> ToolEnv:
    """A running item on `digest` (a new document row of Berlin when None) whose task names
    `task_operator`. The harness fixture keeps `source_document` rows, so each new row is a
    new edition of a new synthetic PDF."""
    with sessionmaker(engine).begin() as session:
        if digest is None:
            last = session.scalar(
                select(func.max(SourceDocument.edition)).where(SourceDocument.operator_id == BERLIN)
            )
            pdf = f"%PDF-1.4 synthetic MKC-365.2 {uuid.uuid4()}".encode()
            digest = add_document(session, BERLIN, pdf, (last or 0) + 1)
        run_id = add_run(session)
        item = add_item(session, run_id, digest, task_operator, 14, concept_key="3.2")
        return ToolEnv(run_id, item.id, digest, "3.2")


# --- stamp_source -----------------------------------------------------------------------------


def test_stamp_source_overwrites_the_operator() -> None:
    stamped = stamp_source(_body(), ORPHAN, operator=BERLIN)
    assert stamped["operator"] == BERLIN
    assert stamped["source"]["document"] == ORPHAN


def test_stamp_source_without_an_operator_keeps_the_sent_one() -> None:
    body = _body()
    assert stamp_source(body, ORPHAN)["operator"] == WRONG
    assert stamp_source(body, None, operator=None)["operator"] == WRONG
    assert body["operator"] == WRONG, "a copy; the input is not changed"


def test_stamp_source_stamps_the_operator_without_a_document_hash() -> None:
    assert stamp_source(_body(), None, operator=BERLIN)["operator"] == BERLIN


def test_stamp_source_leaves_a_body_that_is_no_object() -> None:
    assert stamp_source(["not", "a", "draft"], ORPHAN, operator=BERLIN) == ["not", "a", "draft"]


# --- item_operator ----------------------------------------------------------------------------


def test_the_document_rows_operator_wins_over_the_task(engine: Engine) -> None:
    env = _item(engine, None, "task-operator")
    with Session(engine) as session:
        assert item_operator(session, env.document_hash, {"operator_id": "task-operator"}) == BERLIN


def test_without_a_document_row_the_tasks_operator_id(engine: Engine) -> None:
    with Session(engine) as session:
        assert item_operator(session, ORPHAN, {"operator_id": "task-operator"}) == "task-operator"
        assert item_operator(session, None, {"operator_id": "task-operator"}) == "task-operator"


def test_neither_gives_none(engine: Engine) -> None:
    with Session(engine) as session:
        assert item_operator(session, ORPHAN, {}) is None
        assert item_operator(session, ORPHAN, {"operator_id": "  "}) is None
        assert item_operator(session, ORPHAN, None) is None


# --- save_draft (the draft row) ---------------------------------------------------------------


def _stored_operators(engine: Engine) -> list[str]:
    with engine.connect() as conn:
        return [r[0] for r in conn.execute(text("select body->>'operator' from draft order by id"))]


def test_save_draft_stores_the_document_rows_operator(engine: Engine) -> None:
    env = _item(engine, None, "task-operator")
    result = _save(default_registry(sessions=sessionmaker(engine)), env)
    assert result.ok, result
    assert _stored_operators(engine) == [BERLIN]


def test_save_draft_stores_the_tasks_operator_without_a_document_row(engine: Engine) -> None:
    env = _item(engine, ORPHAN, BERLIN)
    result = _save(default_registry(sessions=sessionmaker(engine)), env)
    assert result.ok, result
    assert _stored_operators(engine) == [BERLIN]


# --- the baseline's keyless save_draft ----------------------------------------------------------


def test_the_baseline_memory_reads_each_items_operator(engine: Engine) -> None:
    from mkc.harness.baseline import RunMemory

    env = _item(engine, None, "task-operator")
    with Session(engine) as session:
        memory = RunMemory.load(session, env.run_id)
    assert memory.operators == {env.item_id: BERLIN}


def test_the_baseline_save_draft_stores_the_items_operator() -> None:
    from mkc.harness.baseline import RunMemory

    memory = RunMemory(run_id=1, operators={2: BERLIN})
    result = _save(default_registry(approvals=memory), ToolEnv(1, 2, ORPHAN, "3.2"))
    assert result.ok, result
    assert memory.approvals[-1]["body"]["operator"] == BERLIN


def test_the_baseline_save_draft_without_a_known_operator_keeps_the_sent_one() -> None:
    from mkc.harness.baseline import RunMemory

    memory = RunMemory(run_id=1)
    result = _save(default_registry(approvals=memory), ToolEnv(1, 2, ORPHAN, "3.2"))
    assert result.ok, result
    assert memory.approvals[-1]["body"]["operator"] == WRONG


# --- the model-facing schema stays ------------------------------------------------------------


def test_the_save_draft_schema_still_has_the_operator() -> None:
    schema = SaveDraftArgs.model_json_schema()
    draft = schema["$defs"][schema["properties"]["draft"]["$ref"].rsplit("/", 1)[-1]]
    assert "operator" in draft["properties"]
    assert "operator" in draft.get("required", [])
