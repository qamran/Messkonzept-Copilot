"""MKC-56 live test: the real NEW Netz catalogue yields 10 concepts (no model call).

Deselected by default. Run on purpose, with the coordinator's go (MKC-365), by
`uv run pytest -m live tests/extraction/test_live_new_netz.py`. The bytes go only to the
in-memory store, never to disk or the repo. The host is slow at times.

Real catalogue (checked by hand 06.12.2026, Stand 10.09.2025, 11 pages, 842 x 595 pt): page 1
is the cover; pages 2 to 11 hold MK 0, 1, 2, 2a, 5, 6, 7, 8, 8a and 8b, one per page. MK 1's
formulas are printed in the right column, the first one wrapped after its `=`. No LBS code
is printed.
"""

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.extraction.conftest import MemoryStore

EXPECTED_HINTS = ["0", "1", "2", "2a", "5", "6", "7", "8", "8a", "8b"]
EXPECTED_PAGES = list(range(2, 12))


@pytest.mark.live
def test_new_netz_yields_10_concepts(
    engine: Engine, sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    from mkc.extraction.fetch import fetch_document, http_get
    from mkc.extraction.new_netz import read_new_netz
    from mkc.extraction.segment import segment_document

    doc = fetch_document("new-netz", sessions=sessions, store=store, get=http_get)
    regions = segment_document(doc, store=store)
    assert [r.number_hint for r in regions] == EXPECTED_HINTS
    assert [r.page for r in regions] == EXPECTED_PAGES
    pdf = next(iter(store.data.values()))
    texts = {r.number_hint: read_new_netz(pdf, r) for r in regions}
    assert all(t.fields.stated_lbs == [] for t in texts.values())
    assert texts["0"].fields.title.startswith("Standardfälle ohne EEG / KWKG")
    assert [f.expression for f in texts["1"].formulas] == [
        "Bezug der allgemeinen Verbrauchseinrichtungen = Bezug Z1",
        "Einspeisung = Einspeisung Z2",
        "Bezug der Erzeugungsanlage = Bezug Z2",
    ]
