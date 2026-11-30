"""MKC-28 rule (b): labels printed in pieces, joined from pdfplumber's words.

Berlin p. 19 (concept 4.2, verified in the MKC-25 truth sheet) prints its diagram labels
skewed: pdfplumber reads `Z`, `2`, `b` as words of one baseline but as lines of their own, so
the line text never shows `Z2b`. The positions below are the page's (read on 30.11.2026).
"""

from typing import Any

from mkc.extraction.validate import join_words


def word(text: str, x0: float, x1: float, top: float, size: float) -> dict[str, Any]:
    return {"text": text, "x0": x0, "x1": x1, "top": top, "size": size}


def test_pieces_on_one_baseline_make_a_label() -> None:
    words = [
        word("Z", 202.6, 211.5, 490.9, 17.7),
        word("2", 215.9, 225.6, 490.9, 17.7),
        word("b", 225.4, 235.4, 490.9, 17.7),
        word("Z", 207.8, 216.7, 341.0, 17.7),
        word("1", 221.1, 230.8, 341.0, 17.7),
    ]
    joined = join_words(words)
    assert "Z2b" in joined and "Z1" in joined, joined


def test_a_subscript_completes_its_word() -> None:
    """SachsenNetze: `Z` in 12 pt, `1` in 8 pt right after it and 5.3 pt lower."""
    joined = join_words([word("Z", 10.9, 18.2, 445.4, 12.0), word("1", 17.4, 21.8, 450.7, 8.0)])
    assert "Z1" in joined, joined


def test_words_far_apart_or_long_stay_apart() -> None:
    words = [
        word("Z", 10.0, 18.9, 100.0, 17.7),
        word("1", 40.0, 49.7, 100.0, 17.7),  # 21 pt away: more than half the size
        word("Z", 10.0, 18.9, 200.0, 17.7),
        word("Verbrauch", 21.0, 90.0, 200.0, 17.7),  # a word, not a piece of a label
        word("G", 10.0, 18.9, 300.0, 17.7),
        word("1", 21.0, 30.7, 310.0, 17.7),  # another baseline
    ]
    assert join_words(words) == []
