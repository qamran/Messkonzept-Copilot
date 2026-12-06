"""MKC-490: the legal-reasons excerpt's edge cases (PR #489 review notes 1, 3 and 5).

- Item 1 (ruling D1): blank text (empty or whitespace only, of any length) gives `""`, never
  more than `MAX_EXCERPT_CHARS`.
- Item 2 (ruling D2): the first line is left out only when it is a heading line in the
  chunker's shape (`§ 9 ...`, `2.1 ...`); a chunk without one (the preamble block) keeps it.
- Item 3 (ruling D3): the excerpt runs in linear time. The slow call runs in a child process
  with a timeout, so the red run fails fast instead of holding the suite.
"""

import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from mkc.rag.excerpt import MAX_EXCERPT_CHARS, excerpt

FILLER = "Der Betreiber veröffentlicht die Bedingungen in einer leicht zugänglichen Form."
BODY = " ".join([FILLER] * 6)  # 6 x 80 characters: over the bound, no query term

BACKEND = Path(__file__).resolve().parents[2]


# Item 1: blank text


def test_empty_text_gives_an_empty_excerpt() -> None:
    assert excerpt("", "Stromspeicher") == ""


@pytest.mark.parametrize(
    "text",
    [" " * 500, "\n" * 450, " \t\n" * 200, chr(0xA0) * 401, " ", "\n", " \t "],
    ids=[
        "spaces-500",
        "newlines-450",
        "mixed-600",
        "nbsp-401",
        "one-space",
        "one-newline",
        "short-mixed",
    ],
)
def test_whitespace_only_text_gives_an_empty_excerpt(text: str) -> None:
    found = excerpt(text, "Stromspeicher")

    assert len(found) == 0, f"blank text of {len(text)} characters came back as {found!r:.40}"


# Item 2: the first line is dropped only when it is a heading


def test_a_preamble_chunk_keeps_its_matching_first_line() -> None:
    first = "Dieses Gesetz regelt den Stromspeicher im Messstellenbetrieb."
    text = first + "\n" + BODY

    found = excerpt(text, "Stromspeicher")

    assert first in found, f"the first line (no heading) was dropped: {found!r}"
    assert len(found) <= MAX_EXCERPT_CHARS


def test_a_preamble_chunk_without_a_match_leads_with_its_first_line() -> None:
    first = "Eingangsformel des Gesetzes."
    text = first + "\n" + BODY

    found = excerpt(text, "Zählpunkt")

    assert found.startswith(first), f"the leading sentences skipped the first line: {found!r}"
    assert len(found) <= MAX_EXCERPT_CHARS


def test_a_preamble_first_line_that_wraps_a_sentence_stays_whole() -> None:
    text = "Gesetz über den Stromspeicher\nund die Datenkommunikation in Energienetzen.\n" + BODY

    found = excerpt(text, "Stromspeicher")

    assert found.startswith(
        "Gesetz über den Stromspeicher und die Datenkommunikation in Energienetzen."
    ), found


@pytest.mark.parametrize(
    "heading",
    [
        "§ 9 Stromspeicher",
        "§ 14a Steuerung von Stromspeichern",
        "§§ 7 bis 9 Stromspeicher",
        "2.1 Stromspeicher",
    ],
)
def test_a_heading_line_is_still_left_out(heading: str) -> None:
    text = heading + "\n" + BODY

    found = excerpt(text, "Stromspeicher")

    assert heading not in found, f"the heading line came into the excerpt: {found!r}"
    assert found.startswith(FILLER)


# Item 3: linear time

TIME_BOUND = 2.0
"""Seconds for one call; the fixed code needs a small part of it, today's code 15 s."""

KILL_AFTER = 8.0
"""The child is killed after this, so a red run fails fast."""

CHILD = textwrap.dedent(
    """
    import sys, time
    from mkc.rag.excerpt import MAX_EXCERPT_CHARS, excerpt
    text = (("x" * 450) + sys.argv[1] + " Der ") * 200
    start = time.perf_counter()
    found = excerpt(text, "Stromspeicher")
    took = time.perf_counter() - start
    assert found and len(found) <= MAX_EXCERPT_CHARS, len(found)
    print(f"TOOK {took:.3f} {len(text)}", flush=True)
    """
)


@pytest.mark.parametrize(
    "joint",
    [".", " 5.", " Nr."],
    ids=["review-shape", "number-before-period", "abbreviation-before-period"],
)
def test_the_excerpt_of_unnatural_text_is_fast(joint: str) -> None:
    started = time.monotonic()
    try:
        done = subprocess.run(
            [sys.executable, "-c", CHILD, joint],
            cwd=BACKEND,
            capture_output=True,
            text=True,
            timeout=KILL_AFTER,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(
            f"excerpt() of (('x' * 450) + {joint!r} + ' Der ') * 200 did not finish within "
            f"{KILL_AFTER}s (killed after {time.monotonic() - started:.1f}s): not linear"
        )

    assert done.returncode == 0, done.stderr
    took = float(done.stdout.split()[1])
    assert took < TIME_BOUND, f"excerpt() took {took:.2f}s (bound {TIME_BOUND}s): not linear"
