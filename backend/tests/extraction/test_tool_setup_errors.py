"""MKC-28.4 (coordinator answers Q1 and Q5).

- Q1: a refused key (`ModelAuthError`) inside a tool's own model call stops the run as
  `setup_error`, as a refused key in the loop's call does; the turn is not stored, so a resume
  repeats the step, and no later call of the turn runs. Every other tool exception stays a
  `tool_failed` result.
- Q5: `read_diagram` takes only renders of the item's own document.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, Item, Run
from mkc.harness.limits import Limits
from mkc.harness.runner import execute_run
from mkc.harness.tools import Tool, ToolEnv, ToolRegistry, ToolTrace
from mkc.models.types import ModelAuthError, ToolCall, TransientModelError
from tests.extraction.conftest import MemoryStore
from tests.extraction.diagrams import (
    BBOX,
    BERLIN,
    PV_PAGE,
    SACHSEN,
    add_document,
    add_item,
    add_run,
    bench,
    catalogue_pdf,
    clean,
    png_ref,
    reading,
    vision_client,
    vision_model,
)
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import PageArgs, call, client_for, turns
from tests.models.fakes import FakeChatModel, ai


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def test_a_refused_key_in_read_diagram_stops_the_run(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    """Render, then read_diagram and save_draft in one turn: the vision call's refused key
    stops the run; the render's turn is stored, the second turn is not, nothing is saved."""
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    pdf = catalogue_pdf()
    store = MemoryStore()
    store.put(pdf)
    with db.begin() as session:
        digest = add_document(session, BERLIN, pdf)
        run_id = add_run(session)
        item_id = add_item(session, run_id, digest, BERLIN, PV_PAGE, state="queued").id
    refused = FakeChatModel(responses=[ai(reading())], error=ModelAuthError("HTTP 401"))
    ops = DocumentOps(db, store, vision=vision_client(refused, []))
    loop = FakeChatModel(
        responses=[
            ai(tool_calls=[call("render_region", "r1", page=PV_PAGE, bbox=list(BBOX), dpi=100)]),
            ai(
                tool_calls=[
                    call("read_diagram", "d1", image_ref=png_ref(pdf, PV_PAGE)),
                    call("save_draft", "s1", draft=valid_draft()),
                ]
            ),
        ]
    )
    with Session(engine) as session:
        execute_run(run_id, session=session, sessions=db, client=client_for(loop),
                    limits=Limits(max_steps_item=4),
                    registry=default_registry(sessions=db, documents=ops))  # fmt: skip
    with db() as session:
        run = session.get_one(Run, run_id)
        assert (run.state, run.stop_reason) == ("stopped", "setup_error")
        assert session.get_one(Item, item_id).state == "running", "the item keeps its place"
        assert session.query(Draft).count() == 0, "save_draft never ran"
    assert [t.number for t in turns(engine, item_id)] == [1]


def _registry(error: Exception, traces: list[ToolTrace] | None = None) -> ToolRegistry:
    def fails(args: object, env: ToolEnv) -> None:
        raise error

    tool = Tool("read", "Read.", PageArgs, fails, side_effect=False, deterministic=True)
    hooks = () if traces is None else (traces.append,)
    return ToolRegistry(item=[tool], run=[], tracers=hooks)


ENV = ToolEnv(run_id=1, item_id=1, document_hash="d", concept_key="c", step=1)


def test_the_registry_lets_a_refused_key_through_after_its_trace() -> None:
    traces: list[ToolTrace] = []
    with pytest.raises(ModelAuthError):
        _registry(ModelAuthError("HTTP 401"), traces).execute(
            ToolCall(id="1", name="read", args={"page": 1}), "item", ENV
        )
    assert [(t.tool, t.ok, t.error_code, t.item_id, t.step) for t in traces] == [
        ("read", False, "tool_failed", 1, 1)
    ]


@pytest.mark.parametrize(
    "error", [TransientModelError("HTTP 503"), RuntimeError("boom"), ValueError("bad")]
)
def test_every_other_tool_error_stays_tool_failed(error: Exception) -> None:
    result = _registry(error).execute(ToolCall(id="1", name="read", args={"page": 1}), "item", ENV)
    assert result.error is not None and result.error.code == "tool_failed", result


def test_read_diagram_refuses_a_render_of_another_document(db: sessionmaker[Session]) -> None:
    b = bench(db, vision_model(reading()), catalogue_pdf())
    ref = b.render(b.item_env(PV_PAGE), PV_PAGE)
    other = catalogue_pdf(pv_extra=["another edition"])
    b.store.put(other)
    with db.begin() as session:
        digest = add_document(session, SACHSEN, other)
        item = add_item(session, b.run_id, digest, SACHSEN, PV_PAGE, concept_key="other-3")
        env = ToolEnv(b.run_id, item.id, digest, item.concept_key, step=1)
    result = b.call(env, "read_diagram", image_ref=ref)
    assert result.error is not None and result.error.code == "invalid_args", result
    assert b.traces == [], "no model call"
