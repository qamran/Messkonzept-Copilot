"""MKC-26: the agentic re-render (feature 36, design 8.1; ruling 8), through the item loop.

A typical agentic step: validation fails, so the model re-renders at a higher DPI and reads
the diagram again. Code never re-renders: `read_diagram` returns its findings, and the model
(a scripted fake here) calls `render_region` and `read_diagram` again. The loop model and the
vision model are separate fakes, so their replies can't interleave.

Also: a real run gets a working `read_diagram`. `execute_run(..., documents=DocumentOps(...))`
with no vision client of its own uses the run's `ModelClient` for the vision call
(assumption 3; the runner wiring is beyond the brief's "legend wiring" grant: coordinator).
"""

import json
from collections.abc import Iterator
from typing import Any

import pytest
from langchain_core.messages import ToolMessage
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item
from mkc.harness.limits import Limits
from mkc.harness.runner import execute_run
from tests.extraction.conftest import MemoryStore
from tests.extraction.diagrams import (
    BBOX,
    BERLIN,
    PV_PAGE,
    Z1,
    add_document,
    add_item,
    add_run,
    catalogue_pdf,
    clean,
    images_sent,
    meter,
    png_ref,
    pngs,
    reading,
    vision_client,
    vision_model,
)
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import call, client_for, turns
from tests.models.fakes import FakeChatModel, ai

LOW, HIGH = 100, 200


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def queued_item(db: sessionmaker[Session], pdf: bytes) -> tuple[int, int]:
    with db.begin() as session:
        digest = add_document(session, BERLIN, pdf)
        run_id = add_run(session)
        item = add_item(session, run_id, digest, BERLIN, PV_PAGE, state="queued")
        return run_id, item.id


def render(call_id: str, dpi: int) -> dict[str, Any]:
    return call("render_region", call_id, page=PV_PAGE, bbox=list(BBOX), dpi=dpi)


def results(engine: Engine, item_id: int) -> list[dict[str, Any]]:
    """Every tool result of the item, in order: `{name, result}`."""
    return [r for t in turns(engine, item_id) for r in t.tool_results]


def item_state(db: sessionmaker[Session], item_id: int) -> str:
    with db() as session:
        return session.get_one(Item, item_id).state


def test_validation_failure_leads_model_to_rerender_higher_dpi(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    pdf = catalogue_pdf()
    store = MemoryStore()
    store.put(pdf)
    run_id, item_id = queued_item(db, pdf)
    low, high = png_ref(pdf, PV_PAGE, LOW), png_ref(pdf, PV_PAGE, HIGH)
    lost = meter("Z2", "Erzeugung", ["Einspeisung"], "Z7")  # misread at low DPI: dangling
    vision = vision_model(reading(meters=[Z1, lost]), reading())
    ops = DocumentOps(db, store, vision=vision_client(vision, []))  # type: ignore[call-arg]
    loop = FakeChatModel(
        responses=[
            ai(tool_calls=[render("r1", LOW)]),
            ai(tool_calls=[call("read_diagram", "d1", image_ref=low)]),
            ai(tool_calls=[render("r2", HIGH)]),
            ai(tool_calls=[call("read_diagram", "d2", image_ref=high)]),
            ai(tool_calls=[call("save_draft", "s1", draft=valid_draft())]),
        ]
    )
    with Session(engine) as session:
        execute_run(
            run_id,
            session=session,
            sessions=db,
            client=client_for(loop),
            limits=Limits(max_steps_item=6),
            registry=default_registry(sessions=db, documents=ops),
        )

    done = results(engine, item_id)
    assert [r["name"] for r in done] == [
        "render_region",
        "read_diagram",
        "render_region",
        "read_diagram",
        "save_draft",
    ]
    first, second = done[1]["result"], done[3]["result"]
    assert first["ok"] and first["data"]["valid"] is False
    assert "dangling_upstream" in {f["code"] for f in first["data"]["findings"]}
    assert second["ok"] and second["data"]["valid"] is True
    assert item_state(db, item_id) in {"draft_saved", "pending_approval"}

    # the model saw the failed validation before it re-rendered
    (told,) = [m for m in loop.seen[2] if isinstance(m, ToolMessage) and m.tool_call_id == "d1"]
    assert "dangling_upstream" in str(told.content)
    # each read sent its own image: the low-DPI PNG, then the high-DPI one
    assert len(vision.seen) == 2
    assert images_sent(vision.seen[0]) == [store.data[low]]
    assert images_sent(vision.seen[1]) == [store.data[high]]
    # only the model's two renders made images; read_diagram rendered nothing itself
    assert pngs(store) == {low, high}


def test_a_real_run_gets_read_diagram_on_the_runs_client(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    """`documents` without a vision client: the runner gives `read_diagram` the run's
    `ModelClient` (one fake serves the loop and, in between, the vision call)."""
    from mkc.extraction.operations import DocumentOps

    pdf = catalogue_pdf()
    store = MemoryStore()
    store.put(pdf)
    run_id, item_id = queued_item(db, pdf)
    ref = png_ref(pdf, PV_PAGE, LOW)
    model = FakeChatModel(
        responses=[
            ai(tool_calls=[render("r1", LOW), call("read_diagram", "d1", image_ref=ref)]),
            ai(reading()),  # the vision call, made inside read_diagram
            ai(tool_calls=[call("save_draft", "s1", draft=valid_draft())]),
        ]
    )
    with Session(engine) as session:
        execute_run(
            run_id,
            session=session,
            sessions=db,
            client=client_for(model),
            limits=Limits(max_steps_item=4),
            documents=DocumentOps(db, store),
        )
    read = results(engine, item_id)[1]
    assert read["name"] == "read_diagram"
    assert read["result"]["ok"], json.dumps(read["result"])[:500]
    assert read["result"]["data"]["valid"] is True
