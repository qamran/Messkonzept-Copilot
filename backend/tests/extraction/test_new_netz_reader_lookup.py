"""MKC-535.1 (lane A2, development agent): the operator lookup behind the page readers.

Ruling A2-16-5: `DocumentOps` looks a document's operator up once per document hash (a memo)
and hands its reader to `extract_text`, `validate.read_region` and `operations._page_text`. A
hash with no document row falls back to Berlin's reading, on the validate and the diagram path
alike. The memo keeps only found operators: a document fetched after a miss is read with its
own reader. A copy made by `with_vision` shares the memo, and each document hash keeps its
own operator.

The synthetic NEW Netz page of `test_new_netz_followups.py` tells the readers apart: Berlin's
reads a stated code and a footnote in its right column, NEW Netz's neither.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import SourceDocument
from mkc.harness.tools import ToolEnv
from tests.extraction.diagrams import Bench, bench, clean, vision_model
from tests.extraction.new_netz_pdf import SIZE, page
from tests.extraction.sachsen_pdf import make_landscape_pdf
from tests.extraction.test_new_netz_followups import (
    BERLIN,
    CONCEPT,
    NEW_NETZ,
    SYMBOL_UNMATCHED,
    CountingSessions,
    _body,
    _pdf,
    _read,
    _region,
    _task,
)
from tests.extraction.validation import CODE, lbs


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def _forget(b: Bench) -> None:
    """Drop the bench document's row: its hash is then unknown."""
    with b.sessions.begin() as session:
        session.execute(delete(SourceDocument).where(SourceDocument.sha256 == b.digest))


def _remember(b: Bench, operator_id: str) -> None:
    with b.sessions.begin() as session:
        session.add(
            SourceDocument(
                operator_id=operator_id,
                edition=1,
                page_count=1,
                url=f"https://{operator_id}.example/m.pdf",
                sha256=b.digest,
                fetched_at=datetime.now(UTC),
            )
        )


def _stated(ops: Any, b: Bench, region: Any) -> list[dict[str, Any]]:
    from mkc.harness.registry import TextArgs

    env = ToolEnv(b.run_id, None, b.digest, region.number_hint)
    args = TextArgs(page=region.page, bbox=list(region.bbox))
    return list(ops.extract_text(args, env)["stated_lbs"])


def test_an_unknown_document_is_checked_with_berlins_reading(db: sessionmaker[Session]) -> None:
    from mkc.extraction.operations import DocumentOps

    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    _forget(b)

    env = ToolEnv(b.run_id, None, b.digest, region.number_hint)
    report = DocumentOps(b.sessions, b.store).check_draft(
        _body(b, NEW_NETZ, codes=[lbs()]), env, task=_task(NEW_NETZ, region)
    )
    assert report["printed_lbs"] == [CODE], report


def test_an_unknown_document_keeps_berlins_footnotes_in_read_diagram(
    db: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The diagram path: with no document row, the `*2)` line is Berlin's footnote again, so
    the marked inverter is matched."""
    import tests.extraction.test_new_netz_followups as followups

    real_bench = followups.bench

    def forgetting_bench(*args: Any, **kwargs: Any) -> Bench:
        b = real_bench(*args, **kwargs)
        _forget(b)
        return b

    monkeypatch.setattr(followups, "bench", forgetting_bench)
    assert SYMBOL_UNMATCHED not in _read(db, NEW_NETZ)


def test_a_miss_is_not_remembered(db: sessionmaker[Session]) -> None:
    """A document fetched after a miss is read with its own reader, not Berlin's."""
    from mkc.extraction.operations import DocumentOps

    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    _forget(b)
    ops = DocumentOps(b.sessions, b.store)

    assert [s["code"] for s in _stated(ops, b, region)] == [CODE]
    _remember(b, NEW_NETZ)
    assert _stated(ops, b, region) == []


def test_a_found_operator_is_remembered_per_document(db: sessionmaker[Session]) -> None:
    """Two documents, two operators, one `DocumentOps`: each keeps its own reader, and a
    second call on either opens no session."""
    from mkc.extraction.operations import DocumentOps

    ours = _pdf()
    region = _region(ours)
    a = bench(db, vision_model(), ours, NEW_NETZ, with_vision=False)
    berlin_pdf = make_landscape_pdf([page(CONCEPT, 1), page(CONCEPT, 2)], SIZE)
    b = bench(db, vision_model(), berlin_pdf, BERLIN, with_vision=False)
    a.store.put(berlin_pdf)
    counting = CountingSessions(db)
    ops = DocumentOps(counting, a.store)  # type: ignore[arg-type]

    for _ in range(2):
        assert _stated(ops, a, region) == []
        assert [s["code"] for s in _stated(ops, b, region)] == [CODE]
    assert counting.opened == 2, f"{counting.opened} sessions for two documents"


def test_a_copy_with_vision_shares_the_lookup(db: sessionmaker[Session]) -> None:
    from mkc.extraction.operations import DocumentOps

    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    counting = CountingSessions(db)
    ops = DocumentOps(counting, b.store)  # type: ignore[arg-type]

    assert _stated(ops, b, region) == []
    copy = ops.with_vision(object())  # type: ignore[arg-type]
    assert _stated(copy, b, region) == []
    assert counting.opened == 1, f"{counting.opened} sessions: the copy looked the operator up"
