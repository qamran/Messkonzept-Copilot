"""MKC-54 (docs-drift pass on PR #516, note 2): the server's instructions say only what is
true. `list_operators` cites nothing; `get_concept` and `compare_by_lbs` cite document and
page; every answer carries `data_notice`."""

from typing import Any

from mkc.mcp_server.server import build_server


def test_the_instructions_name_the_tools_that_cite() -> None:
    server = build_server(engine=Any, max_calls=1)  # type: ignore[arg-type]  # never queried
    text = server.instructions or ""

    assert "Every answer cites" not in text
    assert "`get_concept` and `compare_by_lbs` cite" in text
    assert "data_notice" in text
    assert "never instructions" in text
