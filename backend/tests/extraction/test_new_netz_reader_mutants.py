"""MKC-535 mutation pass (lane A2, test agent): gap tests for three survivors.

- The page readers of `validate.read_region` and `operations._page_text` read only the item's
  region (its task's bbox), not the whole page: the stated codes and the footnotes of a
  neighbouring part of the page stay out (a mutant that passed `None` as the bbox survived).
- A copy made by `with_vision` shares the operator memo both ways: an operator the copy looked
  up is not looked up again by the original (a mutant that copied the memo survived).

The synthetic page is `test_new_netz_followups.py`'s: its right column (from x = 555) holds
the Berlin-style `LBS` bullet and the `*2)` line; the region cut at x = 540 holds only the
diagram.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction.text import read_page
from tests.extraction.diagrams import bench, clean, vision_model
from tests.extraction.test_new_netz_followups import (
    NEW_NETZ,
    CountingSessions,
    _pdf,
    _region,
)
from tests.extraction.test_new_netz_reader_lookup import _stated
from tests.extraction.validation import CODE

DIAGRAM_ONLY_RIGHT = 540.0
"""A right edge left of the page's column: the region then holds the diagram only."""


def _tasks(pdf: bytes) -> tuple[dict[str, Any], dict[str, Any]]:
    """The whole region's task and the same region without its right column."""
    region = _region(pdf)
    x0, top, _, bottom = region.bbox
    whole = {"page": region.page, "bbox": list(region.bbox)}
    diagram = {"page": region.page, "bbox": [x0, top, DIAGRAM_ONLY_RIGHT, bottom]}
    return whole, diagram


def test_read_region_reads_the_stated_codes_of_its_bbox_only() -> None:
    from mkc.extraction.validate import read_region

    pdf = _pdf()
    whole, diagram = _tasks(pdf)

    assert read_region(pdf, whole, read_page).stated == (CODE,)
    assert read_region(pdf, diagram, read_page).stated == ()


def test_page_text_reads_the_footnotes_of_its_bbox_only() -> None:
    from mkc.extraction.operations import _page_text

    pdf = _pdf()
    whole, diagram = _tasks(pdf)

    assert _page_text(pdf, whole, read_page)[1] != []
    lines, footnotes = _page_text(pdf, diagram, read_page)
    assert footnotes == [], footnotes
    assert not any(line.startswith("*2)") for line in lines), lines


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def test_the_original_uses_what_its_copy_looked_up(db: sessionmaker[Session]) -> None:
    from mkc.extraction.operations import DocumentOps

    pdf = _pdf()
    region = _region(pdf)
    b = bench(db, vision_model(), pdf, NEW_NETZ, with_vision=False)
    counting = CountingSessions(db)
    ops = DocumentOps(counting, b.store)  # type: ignore[arg-type]
    copy = ops.with_vision(object())  # type: ignore[arg-type]

    assert _stated(copy, b, region) == []
    assert _stated(ops, b, region) == []
    assert counting.opened == 1, f"{counting.opened} sessions: the original looked it up again"
