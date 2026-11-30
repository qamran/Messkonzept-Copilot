"""MKC-26 ruling 13: carried wording fixes from MKC-25 (decision 87).

The go/no-go truth sheet was drafted by the coordinator and verified by the user; the user did
not fill it in. `vision_check.py`'s module docstring and the sheet's header say so.
"""

from pathlib import Path

import mkc.extraction.vision_check as vision_check

BACKEND = Path(__file__).resolve().parents[2]
SHEET = BACKEND / "data" / "go_no_go" / "truth.yaml"


def test_the_module_docstring_says_drafted_and_verified() -> None:
    doc = " ".join((vision_check.__doc__ or "").split())
    assert "the user filled in" not in doc
    assert "verified" in doc and "drafted" in doc


def test_the_sheet_header_says_drafted_and_verified() -> None:
    header = " ".join(SHEET.read_text(encoding="utf-8").splitlines()[:2])
    assert "truth, filled in" not in header
    assert "verified" in header and "drafted" in header
