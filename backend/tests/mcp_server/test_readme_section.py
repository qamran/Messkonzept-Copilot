"""MKC-54 (success criterion "Security notes (confused deputy, rate limits) in the README",
ruling M5): one new section at the end of README.md, "MCP server", with the security notes;
`scripts/check_readme.py` stays green.
"""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def section() -> str:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## (.+)$", text, flags=re.MULTILINE)
    assert headings and headings[-1].strip() == "MCP server", headings
    return text[text.rindex("## MCP server") :]


def test_the_readme_ends_with_the_mcp_server_section() -> None:
    assert "`mkc mcp serve`" in section()


def test_the_section_names_the_three_tools() -> None:
    body = section()
    for tool in ("list_operators", "get_concept", "compare_by_lbs"):
        assert f"`{tool}`" in body, tool


def test_the_section_carries_the_security_notes() -> None:
    body = section().lower()
    assert "confused deputy" in body
    assert "rate limit" in body
    assert "read-only" in body
    assert "stdio" in body
    assert "http" in body  # why there is no remote (HTTP) transport
    assert "mkc_mcp_max_calls_per_session" in body


def test_check_readme_still_passes() -> None:
    spec = importlib.util.spec_from_file_location(
        "check_readme", ROOT / "scripts" / "check_readme.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.problems() == []
