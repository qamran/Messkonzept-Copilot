"""Helpers for reading CLI output in tests (MKC-439 item 6).

Typer forces a Rich terminal when GITHUB_ACTIONS (or FORCE_COLOR, PY_COLORS) is set, as in
CI, and Rich then styles parts of a word apart (the "-" and "-items" of an option). Tests read
the plain text through `strip_ansi` instead of an inline `re.sub` each (PR #427, PR #430).
"""

import re

# A CSI escape: ESC "[", parameter bytes (digits, ";", "?" and the like), then one final byte.
_CSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def strip_ansi(text: str) -> str:
    """Return `text` without its ANSI CSI escape sequences (colours, cursor moves)."""
    return _CSI.sub("", text)
