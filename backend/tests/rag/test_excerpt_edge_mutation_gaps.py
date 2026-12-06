"""MKC-490 mutation pass: gap tests for the mutants the other excerpt tests let live.

- H4, H5: a numbered first line is a section heading only up to `_SECTION_MAX_LINE` (120)
  characters, as in the chunker; a longer one is body text and stays in the excerpt.
- E1: an abbreviation at the very start of the text still keeps its sentence together.
- E8: a list number after more than one whitespace character still continues its sentence.
"""

import pytest

from mkc.rag.excerpt import excerpt, sentences

FILLER = "Der Betreiber veröffentlicht die Bedingungen in einer leicht zugänglichen Form."
BODY = " ".join([FILLER] * 6)
SECTION_MAX_LINE = 120


def _numbered_line(length: int) -> str:
    line = "2.1 Der Stromspeicher wird getrennt gemessen und"
    line += " x" * ((length - len(line)) // 2)
    line += "x" * (length - len(line))
    assert len(line) == length
    return line


def test_a_numbered_first_line_of_the_bound_is_a_heading() -> None:
    first = _numbered_line(SECTION_MAX_LINE)

    found = excerpt(first + "\n" + BODY, "Stromspeicher")

    assert "Stromspeicher" not in found, found
    assert found.startswith(FILLER)


def test_a_numbered_first_line_over_the_bound_is_body_text() -> None:
    first = _numbered_line(SECTION_MAX_LINE + 1)

    found = excerpt(first + "\n" + BODY, "Stromspeicher")

    assert found.startswith("2.1 Der Stromspeicher"), found


@pytest.mark.parametrize("text", ["Abs. Der Text folgt.", "Vgl. Die Regel gilt."])
def test_an_abbreviation_at_the_start_of_the_text_ends_no_sentence(text: str) -> None:
    assert sentences(text) == [text]


@pytest.mark.parametrize("gap", ["  ", " \n ", "\t\t"])
def test_a_list_number_after_a_run_of_whitespace_ends_no_sentence(gap: str) -> None:
    text = f"Im Sinne dieses Gesetzes sind{gap}5. Netz das Netz."

    assert sentences(text) == [" ".join(text.split())]
