"""MKC-26 settings (development agent): the pixel cap of `render_region` (PR #225 finding 7)
and where the prompts are read from (`MKC_PROMPTS_DIR`, ruling 5).

A4 at 1200 dpi is about 139 megapixels; the DPI cap alone allows it. The pixel cap refuses a
render whose bitmap would be larger than `render_max_pixels` before anything is drawn.
"""

import hashlib
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.tools import ToolEnv
from mkc.models.types import ToolCall
from tests.extraction.conftest import A4, Box, MemoryStore, Text, layout_pdf

BACKEND = Path(__file__).resolve().parents[2]
BBOX = [72.0, 72.0, 144.0, 216.0]  # 100 x 200 px at 100 dpi: 20,000 pixels


def _render(sessions: sessionmaker[Session], store: MemoryStore, dpi: int, **ops: int) -> bool:
    from mkc.extraction.operations import DocumentOps
    from mkc.harness.registry import default_registry

    pdf = layout_pdf([[Text(80, 80, "Z1"), Box(72, 72, 144, 216)]], A4)
    store.put(pdf)
    registry = default_registry(documents=DocumentOps(sessions, store, **ops))  # type: ignore[arg-type]
    env = ToolEnv(1, 2, hashlib.sha256(pdf).hexdigest(), "3")
    call = ToolCall(id="r", name="render_region", args={"page": 1, "bbox": BBOX, "dpi": dpi})
    result = registry.execute(call, "item", env)
    if not result.ok:
        assert result.error is not None and result.error.code == "invalid_args"
        assert "pixel" in result.error.message
    return result.ok


def test_the_pixel_cap_is_a_setting_that_allows_a_page_at_300_dpi() -> None:
    from mkc.config import Settings

    cap = Settings().render_max_pixels
    a4_at_300 = round(595 * 300 / 72) * round(842 * 300 / 72)  # about 8.7 megapixels
    assert a4_at_300 <= cap < 595 * 842 * (1200 / 72) ** 2


def test_a_render_over_the_pixel_cap_is_refused_before_drawing(
    engine: Engine, sessions: sessionmaker[Session], store: MemoryStore
) -> None:
    assert _render(sessions, store, 100, render_max_pixels=20_100)
    puts = store.puts
    assert not _render(sessions, store, 101, render_max_pixels=20_100)
    assert store.puts == puts + 1, "only the PDF was put again; no image"


def test_the_pixel_cap_comes_from_the_environment(
    engine: Engine,
    sessions: sessionmaker[Session],
    store: MemoryStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MKC_RENDER_MAX_PIXELS", "20100")
    assert _render(sessions, store, 100)
    assert not _render(sessions, store, 101)


def test_the_prompts_dir_defaults_to_the_repo_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.extraction.diagram import prompts_dir

    monkeypatch.delenv("MKC_PROMPTS_DIR", raising=False)
    assert prompts_dir() == BACKEND / "prompts"


def test_the_prompts_dir_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.extraction.diagram import prompts_dir

    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path))
    assert prompts_dir() == tmp_path
