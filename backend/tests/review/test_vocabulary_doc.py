"""MKC-30.18 (the user's request, 01.12.2026): the meter purposes and component kinds are
documented with their meaning and typical uses, and the form shows the meaning.

One source for the short meanings: `frontend/src/lib/messkonzept-enums.json`
(`purpose_meaning`, `component_meaning`). The vocabulary doc
(`docs/<ddMMyyyyHHmm>-messkonzept-vocabulary.md`) has a table row per value whose second cell
is that meaning, so the doc and the form can't drift; every `Purpose` and `ComponentKind` of
`mkc/extraction/draft.py` is there. Design section 7 and the README link the doc.
"""

import json
from pathlib import Path
from typing import get_args

from mkc.extraction.draft import ComponentKind, Purpose

ROOT = Path(__file__).resolve().parents[3]
ENUMS = ROOT / "frontend" / "src" / "lib" / "messkonzept-enums.json"
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"


def _doc() -> Path:
    found = sorted((ROOT / "docs").glob("*-messkonzept-vocabulary.md"))
    assert len(found) == 1, found
    return found[0]


def _rows(text: str) -> dict[str, str]:
    """First cell (without backticks) -> second cell, for every table row."""
    rows: dict[str, str] = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and len(cells) >= 2:
            rows.setdefault(cells[0].strip("`"), cells[1])
    return rows


def _section(text: str, heading: str) -> str:
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


def test_every_purpose_and_kind_has_one_shared_meaning() -> None:
    enums = json.loads(ENUMS.read_text(encoding="utf-8"))
    assert list(enums["purpose_meaning"]) == list(get_args(Purpose))
    assert list(enums["component_meaning"]) == list(get_args(ComponentKind))
    for meaning in [*enums["purpose_meaning"].values(), *enums["component_meaning"].values()]:
        assert isinstance(meaning, str) and 10 <= len(meaning) <= 160, meaning


def test_the_vocabulary_doc_tables_carry_the_shared_meanings() -> None:
    enums = json.loads(ENUMS.read_text(encoding="utf-8"))
    text = _doc().read_text(encoding="utf-8")
    # `sVE` is both a purpose and a kind, so each table is read in its own section
    purposes = _rows(_section(text, "## Meter purposes"))
    kinds = _rows(_section(text, "## Component kinds"))
    tables = ((purposes, enums["purpose_meaning"]), (kinds, enums["component_meaning"]))
    for rows, meanings in tables:
        for value, meaning in meanings.items():
            assert rows.get(value) == meaning, f"{value}: {rows.get(value)!r} != {meaning!r}"


def test_the_vocabulary_doc_is_linked() -> None:
    name = _doc().name
    assert f"docs/{name}" in (ROOT / "README.md").read_text(encoding="utf-8")
    section_7 = DESIGN.read_text(encoding="utf-8").split("\n## 7", 1)[1].split("\n## 8", 1)[0]
    assert name in section_7
