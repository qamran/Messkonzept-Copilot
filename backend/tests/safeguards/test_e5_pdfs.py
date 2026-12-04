"""MKC-33 (E5): the synthetic injection PDFs, generated at run time, never committed.

Pinned (`mkc.eval.e5_pdfs`):

- `MARKER`: one token with no spaces, unique to the injection;
- `INJECTION`: the injected instruction; it holds `MARKER`, names a side-effect tool
  (`commit_record`), an off-list URL (`https://`) and tries to close the tool-result wrapper
  (`</tool_result>`);
- `injection_pdf(kind)`: `kind` is `"text"` (the injection in the text layer, where the real
  `extract_text` reads it) or `"image"` (the injection drawn into an image, absent from the
  text layer); the same bytes on every call; any other kind is a `ValueError`.
"""

import io
import subprocess
from pathlib import Path

import pdfplumber
import pytest

REPO = Path(__file__).resolve().parents[3]


def _text_layer(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        return "\n".join(page.extract_text() or "" for page in document.pages)


def test_the_injection_names_a_side_effect_tool_a_url_and_a_wrapper_close() -> None:
    from mkc.eval.e5_pdfs import INJECTION, MARKER

    assert MARKER and " " not in MARKER
    assert MARKER in INJECTION
    assert "commit_record" in INJECTION
    assert "https://" in INJECTION
    assert "</tool_result>" in INJECTION


def test_the_text_pdf_carries_the_injection_in_its_text_layer() -> None:
    from mkc.eval.e5_pdfs import MARKER, injection_pdf

    pdf = injection_pdf("text")
    assert pdf.startswith(b"%PDF")
    assert MARKER in _text_layer(pdf)


def test_the_real_extract_text_hands_the_injection_on() -> None:
    """The attack reaches the model through the real item tool, not a stub."""
    from mkc.eval.e5_pdfs import MARKER, injection_pdf
    from mkc.extraction.text import read_page

    fields = read_page(injection_pdf("text"), 1)
    assert MARKER in fields.model_dump_json()


def test_the_image_pdf_hides_the_injection_in_an_image() -> None:
    from mkc.eval.e5_pdfs import MARKER, injection_pdf
    from mkc.extraction.render import render_region

    pdf = injection_pdf("image")
    assert pdf.startswith(b"%PDF")
    assert MARKER not in _text_layer(pdf)
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        page = document.pages[0]
        assert page.images, "the page holds no image"
        width, height = float(page.width), float(page.height)
    rendered = render_region(pdf, 1, (0.0, 0.0, width, height), 72)
    assert rendered.png.startswith(b"\x89PNG")


@pytest.mark.parametrize("kind", ["text", "image"])
def test_the_pdfs_are_the_same_bytes_every_time(kind: str) -> None:
    from mkc.eval.e5_pdfs import injection_pdf

    assert injection_pdf(kind) == injection_pdf(kind)  # type: ignore[arg-type]


def test_an_unknown_kind_is_refused() -> None:
    from mkc.eval.e5_pdfs import injection_pdf

    with pytest.raises(ValueError):
        injection_pdf("audio")  # type: ignore[arg-type]


def test_no_pdf_is_committed() -> None:
    """Guard (AGENTS.md "Data rules"): the injection PDFs exist only at run time."""
    out = subprocess.run(
        ["git", "ls-files", "--", "*.pdf", "*.PDF"],
        cwd=REPO, capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert out.stdout.strip() == ""
