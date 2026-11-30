"""MKC-26.3 (development agent; the coordinator's answer of 30.11.2026): the vision call inside
`read_diagram` counts against the item's and the run's cost limits and is traced in the item's
scope. Its retry is the one corrective re-prompt, not an extra loop step.

The loop model and the vision model are separate fakes; both price a reply (100 input and 20
output tokens) at `STEP_COST`.
"""

from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Run
from mkc.harness.limits import Limits
from mkc.harness.runner import execute_run
from mkc.models.client import CallTrace, TraceScope
from tests.extraction.conftest import MemoryStore
from tests.extraction.diagrams import (
    BBOX,
    BERLIN,
    PV_PAGE,
    add_document,
    add_item,
    add_run,
    catalogue_pdf,
    clean,
    png_ref,
    reading,
    vision_client,
    vision_model,
)
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import STEP_COST, call, client_for, turns
from tests.models.fakes import FakeChatModel, ai

NO_LABEL = '{"meters": [{"purpose": "Bezug", "directions": ["Bezug"]}], "components": []}'


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def run_one(
    engine: Engine, db: sessionmaker[Session], vision_replies: list[str], limits: Limits
) -> tuple[int, int, list[CallTrace]]:
    """One item: render, read_diagram, save; returns the run, the item and the vision traces."""
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    pdf = catalogue_pdf()
    store = MemoryStore()
    store.put(pdf)
    with db.begin() as session:
        digest = add_document(session, BERLIN, pdf)
        run_id = add_run(session)
        item_id = add_item(session, run_id, digest, BERLIN, PV_PAGE, state="queued").id
    traces: list[CallTrace] = []
    ops = DocumentOps(db, store, vision=vision_client(vision_model(*vision_replies), traces))
    ref = png_ref(pdf, PV_PAGE)
    loop = FakeChatModel(
        responses=[
            ai(tool_calls=[call("render_region", "r1", page=PV_PAGE, bbox=list(BBOX), dpi=100)]),
            ai(tool_calls=[call("read_diagram", "d1", image_ref=ref)]),
            ai(tool_calls=[call("save_draft", "s1", draft=valid_draft())]),
        ]
    )
    with Session(engine) as session:
        execute_run(
            run_id,
            session=session,
            sessions=db,
            client=client_for(loop),
            limits=limits,
            registry=default_registry(sessions=db, documents=ops),
        )
    return run_id, item_id, traces


def test_the_vision_cost_is_in_the_turn_that_called_read_diagram(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    _, item_id, _ = run_one(engine, db, [reading()], Limits(max_steps_item=4))
    assert [t.cost_eur for t in turns(engine, item_id)] == [STEP_COST, 2 * STEP_COST, STEP_COST]


def test_the_corrective_reprompt_is_paid_but_is_no_extra_step(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    _, item_id, traces = run_one(engine, db, [NO_LABEL, reading()], Limits(max_steps_item=4))
    rows = turns(engine, item_id)
    assert [t.number for t in rows] == [1, 2, 3]
    assert [t.cost_eur for t in rows] == [STEP_COST, 3 * STEP_COST, STEP_COST]
    assert len(traces) == 2


def test_the_vision_call_is_traced_in_the_items_scope(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    run_id, item_id, traces = run_one(engine, db, [reading()], Limits(max_steps_item=4))
    assert [(t.role, t.method, t.scope) for t in traces] == [
        ("extract_vision", "vision", TraceScope(run_id, item_id, 2))
    ]


def test_the_vision_cost_counts_against_the_run_cost_limit(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    """Without the vision call the run would have spent 0.0006 before the save and saved."""
    limits = Limits(max_steps_item=4, max_cost_eur=Decimal("0.0008"))
    run_id, item_id, _ = run_one(engine, db, [reading()], limits)
    with db() as session:
        run = session.get_one(Run, run_id)
        assert (run.state, run.stop_reason) == ("stopped", "cost_limit")
    assert len(turns(engine, item_id)) == 2, "no step after the limit"
