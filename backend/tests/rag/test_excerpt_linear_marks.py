"""MKC-490 item 3 (ruling D7, decision 212): the development agent's own linear-time cases.

The test agent's three shapes have 200 sentence marks each, so a fix that is still quadratic in
the number of marks passes them. These texts have tens of thousands of marks: each mark's cost
must not grow with the text before it. Each call runs in a child process that is killed after
`KILL_AFTER` seconds, as in `test_excerpt_edge_cases.py`.

The last tests pin which periods end a sentence after the change: the list number's lead-in
reads as before, and a period after a line break reads no word before it.
"""

import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from mkc.rag.excerpt import sentences

BACKEND = Path(__file__).resolve().parents[2]

TIME_BOUND = 2.0
"""Seconds for one call; the fixed code needs a small part of it."""

KILL_AFTER = 8.0

CHILD = textwrap.dedent(
    """
    import sys, time
    from mkc.rag.excerpt import MAX_EXCERPT_CHARS, excerpt
    text = sys.argv[1] * int(sys.argv[2])
    start = time.perf_counter()
    found = excerpt(text, sys.argv[3])
    took = time.perf_counter() - start
    assert found and len(found) <= MAX_EXCERPT_CHARS, len(found)
    print(f"TOOK {took:.3f} {len(text)}", flush=True)
    """
)


@pytest.mark.parametrize(
    ("unit", "count", "query"),
    [
        ("Ok. ", 30000, "Stromspeicher"),  # a short word before every mark
        ("ist 5. Der ", 12000, "Stromspeicher"),  # a list number before every mark
        ("Nr. Der ", 15000, "Stromspeicher"),  # an abbreviation before every mark
        ("am 1. Januar. ", 10000, "Stromspeicher"),  # a date's day, then a month
        ("Der Stromspeicher. ", 8000, "Stromspeicher"),  # every sentence matches
    ],
    ids=["short-words", "list-numbers", "abbreviations", "dates", "all-match"],
)
def test_the_excerpt_of_a_text_with_many_marks_is_fast(unit: str, count: int, query: str) -> None:
    started = time.monotonic()
    try:
        done = subprocess.run(
            [sys.executable, "-c", CHILD, unit, str(count), query],
            cwd=BACKEND,
            capture_output=True,
            text=True,
            timeout=KILL_AFTER,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(
            f"excerpt() of {unit!r} * {count} did not finish within {KILL_AFTER}s "
            f"(killed after {time.monotonic() - started:.1f}s): not linear"
        )

    assert done.returncode == 0, done.stderr
    took = float(done.stdout.split()[1])
    assert took < TIME_BOUND, f"excerpt() took {took:.2f}s (bound {TIME_BOUND}s): not linear"


# Which periods end a sentence (decision 212 (3)): the scan back reads the same words as before.


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Es sind 5. Netz das Netz.", ["Es sind 5. Netz das Netz."]),  # a list number
        ("Es xoder 5. Der Rest.", ["Es xoder 5.", "Der Rest."]),  # "oder" inside a word
        ("Es gilt, 5. Der Rest.", ["Es gilt, 5. Der Rest."]),  # a list number after a comma
        (" 5. Der Rest.", ["5. Der Rest."]),  # a list number at the text's start
        ("5. Der Rest.", ["5.", "Der Rest."]),  # no whitespace before the number
    ],
)
def test_the_list_number_lead_in_is_read_as_before(text: str, expected: list[str]) -> None:
    assert sentences(text) == expected


def test_a_period_after_a_line_break_reads_no_word_before_it() -> None:
    # The old `(\S+)$` search also matched before one trailing newline, so it read "Nr" across
    # the line break; the scan back stops at the whitespace (decision 212 (3)).
    assert sentences("Es gilt Nr\n. Der Rest folgt.") == ["Es gilt Nr .", "Der Rest folgt."]
    assert sentences("Es sind 5\n. Netz das Netz.") == ["Es sind 5 .", "Netz das Netz."]
