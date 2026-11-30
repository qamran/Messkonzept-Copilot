"""MKC-25 mutation pass: rules of `scripts/check_go_no_go.py` the first tests left open.

- A header with no separator row under it is not the table (survivor C6).
- A row with a missing cell fails (C7).
- Two decision lines fail even when both say go (C11).
- The table ends at its first non-table line: a later table in the section is not counted
  (C13).
"""

from pathlib import Path

from tests.test_check_go_no_go import (  # noqa: F401  (`root` is a fixture)
    GO,
    HEADER,
    good_rows,
    problems,
    root,
    table,
    write_section,
)


def test_a_header_without_a_separator_is_not_the_table(root: Path) -> None:  # noqa: F811
    rows = "\n".join("| " + " | ".join(r) + " |" for r in good_rows())
    write_section(root, f"{HEADER}\n| x | yes | yes | yes |\n{rows}\n\n{GO}")
    assert problems(root)


def test_a_row_with_a_missing_cell_fails(root: Path) -> None:  # noqa: F811
    rows = good_rows()
    rows[1] = rows[1][:3]
    write_section(root, table(rows) + "\n" + GO)
    assert problems(root)


def test_two_go_decisions_fail(root: Path) -> None:  # noqa: F811
    write_section(root, table(good_rows()) + "\n" + GO + "\n\n" + GO)
    assert problems(root)


def test_a_later_table_in_the_section_is_not_counted(root: Path) -> None:  # noqa: F811
    later = "| run | cost |\n| --- | --- |\n| live | EUR 0.01 |\n"
    write_section(root, table(good_rows()) + "\nNotes.\n\n" + later + "\n" + GO)
    assert problems(root) == []
