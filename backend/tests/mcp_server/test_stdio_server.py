"""MKC-54 (success criterion "Tested with an MCP client", rulings M1, M3, M4 and M6).

The server runs as a subprocess over stdio (`mkc mcp serve`), started by the official MCP
Python SDK's client (`mcp.client.stdio.stdio_client`), against the throwaway test database
on the Postgres server in `DATABASE_URL` (seeded here; see `conftest.py`). The SDK client
passes only a few variables to the child by default, so the test hands it the database URL
and the call limit itself.

Red until the `mcp` package is a dependency and `mkc.mcp_server` and the `mcp` CLI sub-app
exist. The tests are sync and drive the async client with `anyio.run`; each session has a
hard timeout, so a hung server fails the test instead of hanging the gate.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

import anyio
from sqlalchemy import Engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from tests.catalogue.shelf import B11, BERLIN, CODE_A, CONDITION, HASH, S35, SACHSEN
from tests.mcp_server.conftest import DRAFT_TITLE, OPERATORS, REVISED_TITLE

BACKEND = Path(__file__).resolve().parents[2]
TOOLS = {"list_operators", "get_concept", "compare_by_lbs"}
TIMEOUT_SECONDS = 90


def params(db: URL, max_calls: int) -> Any:
    from mcp import StdioServerParameters

    env = dict(os.environ)
    env["DATABASE_URL"] = db.render_as_string(hide_password=False)
    env["MKC_MCP_MAX_CALLS_PER_SESSION"] = str(max_calls)
    return StdioServerParameters(
        command=sys.executable,
        args=["-c", "from mkc.cli import app; app()", "mcp", "serve"],
        env=env,
        cwd=str(BACKEND),
    )


def session_run(db: URL, max_calls: int, script: Any) -> Any:
    """Start one server process, open one MCP session, run `script(session)`."""
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    async def main() -> Any:
        with anyio.fail_after(TIMEOUT_SECONDS):
            async with (
                stdio_client(params(db, max_calls)) as (read, write),
                ClientSession(read, write) as session,
            ):
                await session.initialize()
                return await script(session)

    return anyio.run(main)


def payload(result: Any) -> Any:
    """A successful tool result as JSON data (structured content, or the text block)."""
    assert not result.isError, result.content
    if getattr(result, "structuredContent", None) is not None:
        return result.structuredContent
    return json.loads(result.content[0].text)


def error_text(result: Any) -> str:
    assert result.isError, result
    return " ".join(getattr(block, "text", "") for block in result.content)


def test_the_server_offers_exactly_the_three_tools_with_bounded_inputs(
    database_env: URL, engine: Engine
) -> None:
    async def script(session: Any) -> Any:
        return (await session.list_tools()).tools

    tools = {tool.name: tool for tool in session_run(database_env, 100, script)}

    assert set(tools) == TOOLS  # read-only: no other tool
    assert set(tools["get_concept"].inputSchema["properties"]) == {"operator_id", "number"}
    assert set(tools["compare_by_lbs"].inputSchema["properties"]) == {"code"}
    for tool in tools.values():
        for name, prop in tool.inputSchema.get("properties", {}).items():
            if prop.get("type") == "string":
                assert "maxLength" in prop, (tool.name, name, prop)
    assert tools["compare_by_lbs"].inputSchema["properties"]["code"]["maxLength"] == 13


def test_the_three_tools_answer_with_citations_over_stdio(
    database_env: URL, engine: Engine, seeded: sessionmaker[Session]
) -> None:
    def counts() -> dict[str, int]:
        with engine.connect() as conn:
            return {
                t: conn.execute(text(f"select count(*) from {t}")).scalar_one()
                for t in ("messkonzept", "operator", "draft", "messkonzept_revision")
            }

    before = counts()

    async def script(session: Any) -> Any:
        return (
            payload(await session.call_tool("list_operators", {})),
            payload(await session.call_tool("get_concept",
                                            {"operator_id": BERLIN, "number": "1.1"})),
            payload(await session.call_tool("compare_by_lbs", {"code": CODE_A})),
        )  # fmt: skip

    operators, concept, compared = session_run(database_env, 100, script)

    assert [row["id"] for row in operators["operators"]] == sorted(OPERATORS)
    assert concept["title"] == B11.title
    assert concept["citation"] == {"document": HASH[BERLIN], "page": B11.page}
    assert {"code": "9991000000033", "provenance": "stated", "condition": CONDITION} in concept[
        "lbs"
    ]
    assert "data" in concept["data_notice"].lower()
    assert [(c["operator_id"], c["provenance"]) for c in compared["concepts"]] == [
        (BERLIN, "stated"),
        (SACHSEN, "inferred"),
    ]
    assert compared["concepts"][1]["citation"] == {"document": HASH[SACHSEN], "page": S35.page}
    wire = json.dumps([operators, concept, compared])
    for hidden in (DRAFT_TITLE, REVISED_TITLE, "user_synthetic_approver"):
        assert hidden not in wire
    assert counts() == before


def test_bad_input_is_a_tool_error_and_the_session_goes_on(
    database_env: URL, engine: Engine, seeded: sessionmaker[Session]
) -> None:
    bad_calls = [
        ("compare_by_lbs", {"code": "999100000001"}),  # 12 digits
        ("compare_by_lbs", {"code": "99910000000170"}),  # 14 digits
        ("compare_by_lbs", {"code": "999100000001X"}),
        ("compare_by_lbs", {"code": 9991000000017}),  # an int: no coercion
        ("compare_by_lbs", {"code": CODE_A, "extra": "x"}),  # an unknown argument
        ("compare_by_lbs", {}),  # a missing argument
        ("get_concept", {"operator_id": "x" * 10_000, "number": "1"}),
        ("get_concept", {"operator_id": BERLIN, "number": "1" * 10_000}),
        ("get_concept", {"operator_id": BERLIN, "number": "9.9"}),  # a draft only: not found
    ]

    async def script(session: Any) -> Any:
        results = [await session.call_tool(name, args) for name, args in bad_calls]
        after = await session.call_tool("compare_by_lbs", {"code": CODE_A})
        return results, after

    results, after = session_run(database_env, 100, script)

    for (name, args), result in zip(bad_calls, results, strict=True):
        assert result.isError, (name, str(args)[:80], result.content)
        assert DRAFT_TITLE not in error_text(result)
    assert len(payload(after)["concepts"]) == 2


def test_the_call_limit_refuses_calls_past_it_and_a_new_session_starts_fresh(
    database_env: URL, engine: Engine, seeded: sessionmaker[Session]
) -> None:
    """M4: the per-session call limit stands for the rate limit. Every tool call counts,
    a refused one too (so a flood of bad calls is limited as well)."""

    async def script(session: Any) -> Any:
        return [
            await session.call_tool("compare_by_lbs", {"code": "bad"}),
            await session.call_tool("list_operators", {}),
            await session.call_tool("list_operators", {}),
            await session.call_tool("get_concept", {"operator_id": BERLIN, "number": "1.1"}),
        ]

    refused_bad, allowed, over, over_again = session_run(database_env, 2, script)

    assert refused_bad.isError
    payload(allowed)
    assert "limit" in error_text(over).lower()
    assert "limit" in error_text(over_again).lower()

    async def fresh(session: Any) -> Any:
        return await session.call_tool("list_operators", {})

    payload(session_run(database_env, 2, fresh))
