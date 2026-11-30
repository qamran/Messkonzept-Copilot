"""MKC-28 (coordinator rulings 4 and 6): the inference call inside a run.

- Its cost joins the loop step that called `validate_draft` and counts against the item's and
  the run's cost limits, like `read_diagram`'s vision call (MKC-26's `charge` path); it is
  traced in the item's scope.
- A refused key in the inference call stops the run as `setup_error` (as a refused key in the
  loop's own call does, MKC-18), instead of burning steps on `tool_failed`.

The loop model and the inference model are separate fakes; both price a reply (100 input and
20 output tokens) at `STEP_COST`. The document prints no code, so inference runs.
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
from mkc.models.types import ModelAuthError
from tests.extraction.conftest import MemoryStore
from tests.extraction.diagrams import (
    BERLIN,
    PV_PAGE,
    add_document,
    add_item,
    add_run,
    clean,
    vision_client,
)
from tests.extraction.validation import document, draft, rationale_reply
from tests.harness.test_loop import STEP_COST, call, client_for, turns
from tests.models.fakes import FakeChatModel, ai


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def run_one(
    engine: Engine, db: sessionmaker[Session], infer_model: FakeChatModel, limits: Limits
) -> tuple[int, int, list[CallTrace]]:
    """One item: `validate_draft` on a draft with no code, then `save_draft`; returns the run,
    the item and the inference model's traces."""
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    pdf = document()
    store = MemoryStore()
    store.put(pdf)
    with db.begin() as session:
        digest = add_document(session, BERLIN, pdf)
        run_id = add_run(session)
        item_id = add_item(session, run_id, digest, BERLIN, PV_PAGE, state="queued").id
    traces: list[CallTrace] = []
    ops = DocumentOps(db, store, vision=vision_client(infer_model, traces))
    body = draft(digest, codes=[])
    loop = FakeChatModel(
        responses=[
            ai(tool_calls=[call("validate_draft", "v1", draft=body)]),
            ai(tool_calls=[call("save_draft", "s1", draft=body)]),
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


def replies(*texts: str) -> FakeChatModel:
    return FakeChatModel(responses=[ai(t) for t in texts])


def test_the_inference_cost_is_in_the_turn_that_called_validate_draft(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    _, item_id, _ = run_one(engine, db, replies(rationale_reply()), Limits(max_steps_item=3))
    assert [t.cost_eur for t in turns(engine, item_id)] == [2 * STEP_COST, STEP_COST]


def test_the_inference_call_is_traced_in_the_items_scope(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    run_id, item_id, traces = run_one(
        engine, db, replies(rationale_reply()), Limits(max_steps_item=3)
    )
    assert [(t.role, t.scope) for t in traces] == [("infer_lbs", TraceScope(run_id, item_id, 1))]


def test_the_inference_cost_counts_against_the_run_cost_limit(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    """Without the inference call the run would have spent 0.0003 before the save and saved."""
    limits = Limits(max_steps_item=3, max_cost_eur=Decimal("0.0005"))
    run_id, item_id, _ = run_one(engine, db, replies(rationale_reply()), limits)
    with db() as session:
        run = session.get_one(Run, run_id)
        assert (run.state, run.stop_reason) == ("stopped", "cost_limit")
    assert len(turns(engine, item_id)) == 1, "no step after the limit"


def test_a_refused_key_in_the_inference_call_stops_the_run(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    """Ruling 6: an auth error is a setup error, not a tool failure the loop steps past."""
    refused = FakeChatModel(responses=[ai("unused")], error=ModelAuthError("HTTP 401"))
    run_id, _, _ = run_one(engine, db, refused, Limits(max_steps_item=3))
    with db() as session:
        run = session.get_one(Run, run_id)
        assert (run.state, run.stop_reason) == ("stopped", "setup_error")
