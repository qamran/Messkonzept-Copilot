"""MKC-26 mutation pass (test agent): tests that kill the wiring survivors, through the
database: the region's text only (O13), a configured vision client kept by the runner (R2),
and the vision spend in the item's cost, also when a tool error escapes the step (C3, C4).
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.limits import Limits
from mkc.harness.runner import RunResult, execute_run
from tests.extraction.conftest import A4, MemoryStore, Text, layout_pdf
from tests.extraction.diagrams import (
    BBOX,
    BERLIN,
    PAGES,
    PLAIN_PAGE,
    PV_PAGE,
    Z1,
    add_document,
    add_item,
    add_run,
    bench,
    clean,
    concept_page,
    device,
    findings_with,
    legend_page,
    png_ref,
    reading,
    vision_client,
    vision_model,
)
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import STEP_COST, call, client_for, turns
from tests.models.fakes import FakeChatModel, ai


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def test_o13_only_the_regions_text_is_cross_checked(db: sessionmaker[Session]) -> None:
    """SachsenNetze prints two concepts per page: a word outside the item's bbox (here right
    of it) must not match a symbol of this concept."""
    pages: list[list[Any]] = [
        [Text(72, 72, "Netz Musterstadt GmbH Messkonzepte", 14)],
        legend_page(),
    ]
    for page in (PV_PAGE, PLAIN_PAGE):
        number, title, diagram, notes = PAGES[page]
        pages.append(concept_page(number, title, diagram, notes))
    pages[PLAIN_PAGE - 1].append(Text(470, 400, "Wechselrichter", 9))  # outside BBOX
    b = bench(db, vision_model(reading(meters=[Z1], components=[device("WR", "Z1")])),
              layout_pdf(pages, A4))  # fmt: skip
    (finding,) = findings_with(b.read(PLAIN_PAGE), "symbol_unmatched")
    assert "WR" in finding


def one_item(engine: Engine, db: sessionmaker[Session]) -> tuple[int, int, bytes, MemoryStore]:
    from tests.extraction.diagrams import catalogue_pdf

    pdf = catalogue_pdf()
    store = MemoryStore()
    store.put(pdf)
    with db.begin() as session:
        digest = add_document(session, BERLIN, pdf)
        run_id = add_run(session)
        item_id = add_item(session, run_id, digest, BERLIN, PV_PAGE, state="queued").id
    return run_id, item_id, pdf, store


def render(call_id: str) -> dict[str, Any]:
    return call("render_region", call_id, page=PV_PAGE, bbox=list(BBOX), dpi=100)


def run(engine: Engine, db: sessionmaker[Session], run_id: int, loop: FakeChatModel,
        **kw: Any) -> RunResult:  # fmt: skip
    with Session(engine) as session:
        return execute_run(run_id, session=session, sessions=db, client=client_for(loop),
                           limits=Limits(max_steps_item=4), **kw)  # fmt: skip


def test_r2_the_runner_keeps_a_configured_vision_client(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    from mkc.extraction.operations import DocumentOps

    run_id, item_id, pdf, store = one_item(engine, db)
    vision = vision_model(reading())
    loop = FakeChatModel(responses=[
        ai(tool_calls=[render("r1"), call("read_diagram", "d1", image_ref=png_ref(pdf, PV_PAGE))]),
        ai(tool_calls=[call("save_draft", "s1", draft=valid_draft())]),
    ])  # fmt: skip
    run(
        engine, db, run_id, loop, documents=DocumentOps(db, store, vision=vision_client(vision, []))
    )
    assert len(vision.seen) == 1, "the configured client made the vision call"
    read = turns(engine, item_id)[0].tool_results[1]
    assert read["name"] == "read_diagram" and read["result"]["ok"], read


def test_c3_the_items_cost_includes_the_vision_call(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    run_id, item_id, pdf, store = one_item(engine, db)
    ops = DocumentOps(db, store, vision=vision_client(vision_model(reading()), []))
    loop = FakeChatModel(responses=[
        ai(tool_calls=[render("r1"), call("read_diagram", "d1", image_ref=png_ref(pdf, PV_PAGE))]),
        ai(tool_calls=[call("save_draft", "s1", draft=valid_draft())]),
    ])  # fmt: skip
    result = run(engine, db, run_id, loop, registry=default_registry(sessions=db, documents=ops))
    (outcome,) = [o for o in result.outcomes if o.item_id == item_id]
    assert outcome.cost_eur == 3 * STEP_COST, "two loop steps and one vision call"
    assert outcome.cost_eur == sum(t.cost_eur for t in turns(engine, item_id))


class Exploding:
    """The real registry, but `extract_text` raises out of `execute` (a harness bug)."""

    def __init__(self, registry: Any) -> None:
        self.registry = registry

    def for_context(self, ctx: Any) -> Any:
        return self.registry.for_context(ctx)

    def execute(self, call_: Any, *args: Any) -> Any:
        if call_.name == "extract_text":
            raise KeyError("bad ctx")
        return self.registry.execute(call_, *args)


def test_c4_the_vision_spend_is_kept_when_a_tool_error_escapes(
    engine: Engine, db: sessionmaker[Session]
) -> None:
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    run_id, item_id, pdf, store = one_item(engine, db)
    ops = DocumentOps(db, store, vision=vision_client(vision_model(reading()), []))
    read = call("read_diagram", "d1", image_ref=png_ref(pdf, PV_PAGE))
    loop = FakeChatModel(responses=[
        ai(tool_calls=[render("r1"), read, call("extract_text", "x1", page=PV_PAGE)]),
    ])  # fmt: skip
    registry = Exploding(default_registry(sessions=db, documents=ops))
    result = run(engine, db, run_id, loop, registry=registry)
    (outcome,) = [o for o in result.outcomes if o.item_id == item_id]
    assert outcome.reason == "tool_error: KeyError"
    assert [t.cost_eur for t in turns(engine, item_id)] == [2 * STEP_COST]
    assert outcome.cost_eur == 2 * STEP_COST
