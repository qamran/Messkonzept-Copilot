"""MKC-508, PR #505 review comment 7455032971 notes 1-3 (red tests, lane A, wave 15; ruling
A-508-2).

- Note 3: `mkc.rag.chunking` has a public `is_heading(line)`, the chunker's own heading rule (a
  `law` paragraph heading, or a `sections` heading of at most 120 characters), and
  `mkc.rag.excerpt` uses it instead of importing private names from the chunker.
- Note 1: decision 212 (1) and `_is_end`'s docstring no longer say the stretches read for two
  marks "do not overlap" (they can, by a bounded amount); row 212 still says each character is
  read a bounded number of times.
- Note 2: `QuotedPassage.excerpt`'s docstring says what a blank quote gives (`""`, decision
  210), not only "`quote` itself when that fits".

`is_heading` is imported inside each test, so each fails on its own while it is missing.
"""

import ast
import itertools
import re
from pathlib import Path

import pytest

from mkc.rag.chunking import _PARAGRAPH, _SECTION, _SECTION_MAX_LINE, chunk_text

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
RAG = ROOT / "backend" / "src" / "mkc" / "rag"

HEADINGS = [
    "§ 1 Anwendungsbereich",
    "§ 14a Steuerung",
    "§§ 7 bis 9 (weggefallen)",
    "§ 3",
    "§ 9 " + "Messstellenbetrieb " * 10,  # a paragraph heading has no length bound
    "1 Allgemeines",
    "2.1 Messung",
    "3. Punkt mit Punkt",
    "2.1.3 " + "x" * 114,  # 120 characters
]
NOT_HEADINGS = [
    "Vorspann ohne Nummer",
    "",
    "Abs. 1 gilt entsprechend.",
    "(1) Der Messstellenbetreiber",
    "2.1 " + "x" * 117,  # 121 characters: a list item, not a heading
    "12:00 Uhr",  # no whitespace after the number: not a section heading
    "Die §§ 7 bis 9",
]


def _old_rule(line: str) -> bool:
    """The rule `excerpt.py` had (MKC-490, decision 211), from the chunker's patterns."""
    if _PARAGRAPH.match(line):
        return True
    return len(line) <= _SECTION_MAX_LINE and _SECTION.match(line) is not None


@pytest.mark.parametrize("line", HEADINGS)
def test_is_heading_is_true_for_a_heading_line(line: str) -> None:
    from mkc.rag.chunking import is_heading

    assert is_heading(line) is True


@pytest.mark.parametrize("line", NOT_HEADINGS)
def test_is_heading_is_false_for_a_body_line(line: str) -> None:
    from mkc.rag.chunking import is_heading

    assert is_heading(line) is False


def test_is_heading_keeps_the_excerpts_old_rule() -> None:
    from mkc.rag.chunking import is_heading

    lines = [*HEADINGS, *NOT_HEADINGS, "4 " + "y" * 200, "§ ", "§x 1", "10.2. Zwei", "1.2"]
    assert [is_heading(line) for line in lines] == [_old_rule(line) for line in lines]


def test_is_heading_holds_for_the_chunkers_own_first_lines() -> None:
    from mkc.rag.chunking import PREAMBLE_REF, is_heading

    law = "Vorspann zum Gesetz.\n\n§ 1 Anwendungsbereich\n(1) Satz eins.\n(2) Satz zwei.\n\n"
    law += "§ 14a Steuerung\nText.\n\n§§ 7 bis 9 (weggefallen)\n"
    sections = "Einleitung ohne Nummer.\n1 Allgemeines\nText.\n2.1 Messung\nMehr Text.\n"
    chunks = [
        *chunk_text(law, source_id="x", layout="law"),
        *chunk_text(sections, source_id="y", layout="sections"),
    ]
    assert len(chunks) >= 6, "the seam: the chunker made the expected chunks"
    for chunk in chunks:
        first = chunk.text.split("\n", 1)[0]
        assert is_heading(first) is (chunk.source_ref != PREAMBLE_REF), (chunk.source_ref, first)


def _chunking_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "mkc.rag.chunking"
        for alias in node.names
    ]


def test_the_excerpt_imports_no_private_name_from_the_chunker() -> None:
    names = _chunking_imports(RAG / "excerpt.py")
    assert [n for n in names if n.startswith("_")] == [], names
    assert "is_heading" in names, "the excerpt uses the chunker's public is_heading"


def test_the_excerpt_does_not_repeat_the_section_rule() -> None:
    source = (RAG / "excerpt.py").read_text(encoding="utf-8")
    for name in ("_PARAGRAPH", "_SECTION", "_SECTION_MAX_LINE"):
        assert not re.search(rf"\b{name}\b", source), f"excerpt.py still names {name}"


# Note 1 ------------------------------------------------------------------------------------


def _row(number: int) -> str:
    rows = re.findall(rf"^\| {number} \|.*$", DESIGN.read_text(encoding="utf-8"), re.M)
    assert len(rows) == 1, f"one row {number} in the decision log"
    return str(rows[0])


def test_decision_212_no_longer_says_the_stretches_do_not_overlap() -> None:
    row = _row(212)
    assert "do not overlap" not in row, "decision 212 (1)'s wording (review note 1)"
    assert "bounded number of times" in row


def test_is_end_no_longer_says_the_runs_do_not_overlap() -> None:
    source = (RAG / "excerpt.py").read_text(encoding="utf-8")
    assert not re.search(r"do\s+not\s+overlap", source), "`_is_end`'s docstring (review note 1)"


# Note 2 ------------------------------------------------------------------------------------


def _field_docstring(path: Path, cls: str, field: str) -> str:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls:
            body = node.body
            for stmt, after in itertools.pairwise(body):
                if (
                    isinstance(stmt, ast.AnnAssign)
                    and isinstance(stmt.target, ast.Name)
                    and stmt.target.id == field
                    and isinstance(after, ast.Expr)
                    and isinstance(after.value, ast.Constant)
                    and isinstance(after.value.value, str)
                ):
                    return after.value.value
    raise AssertionError(f"no docstring for {cls}.{field}")


def test_the_quoted_passage_excerpt_docstring_names_a_blank_quote() -> None:
    doc = _field_docstring(RAG / "passages.py", "QuotedPassage", "excerpt")
    assert re.search(r"\bblank\b", doc, re.I), doc
    assert '""' in doc, doc
