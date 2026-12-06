"""MKC-54 mutation pass (test agent): gap tests for the mutants the first suite let live.

- The server in process (the SDK's `mcp.Client` on a `build_server` instance, against the
  throwaway test database): the schemas forbid extra properties (`additionalProperties:
  false`) and pin their bounds; the tools are marked read-only; every call counts toward the
  limit, an unknown tool name, an unknown argument and a bad value too (decision 223, ruling
  M11); the catalogue's refusals reach the client with their own message (M13).
- The catalogue in process: the exact length bounds of `get_concept`'s arguments, `CallLimit`
  refuses a limit below 1, and an invalid newest record is an error even when an older valid
  version exists (ruling M16).
"""

from datetime import timedelta
from typing import Any

import anyio
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.catalogue.shelf import BERLIN, CODE_A, SACHSEN, Rec
from tests.mcp_server.test_versions_and_invalid import EARLY, INVALID_TITLE, NEW_DOC, OLD_DOC, add

TIMEOUT_SECONDS = 60


def catalogue() -> Any:
    from mkc.mcp_server import catalogue as module

    return module


def in_process(engine: Engine, max_calls: int, script: Any) -> Any:
    """One in-process MCP session on a fresh server; returns `script(client)`."""
    from mcp import Client

    from mkc.mcp_server.server import build_server

    async def main() -> Any:
        with anyio.fail_after(TIMEOUT_SECONDS):
            async with Client(build_server(engine, max_calls)) as client:
                return await script(client)

    return anyio.run(main)


def error_text(result: Any) -> str:
    assert result.is_error, result
    return " ".join(getattr(block, "text", "") for block in result.content)


# --- schemas and annotations ----------------------------------------------------------------


def test_every_schema_forbids_extra_arguments_and_pins_its_bounds(engine: Engine) -> None:
    async def script(client: Any) -> Any:
        return (await client.list_tools()).tools

    tools = {tool.name: tool for tool in in_process(engine, 10, script)}

    for tool in tools.values():
        assert tool.input_schema.get("additionalProperties") is False, tool.name
    concept = tools["get_concept"].input_schema["properties"]
    assert (concept["operator_id"]["minLength"], concept["operator_id"]["maxLength"]) == (1, 64)
    assert (concept["number"]["minLength"], concept["number"]["maxLength"]) == (1, 32)
    code = tools["compare_by_lbs"].input_schema["properties"]["code"]
    assert (code["minLength"], code["maxLength"], code["pattern"]) == (13, 13, "^[0-9]{13}$")


def test_every_tool_is_marked_read_only(engine: Engine) -> None:
    async def script(client: Any) -> Any:
        return (await client.list_tools()).tools

    for tool in in_process(engine, 10, script):
        assert tool.annotations.read_only_hint is True, tool.name
        assert tool.annotations.destructive_hint is False, tool.name


# --- the call limit (decision 223, ruling M11) ----------------------------------------------


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("no_such_tool", {}),
        ("compare_by_lbs", {"code": CODE_A, "extra": "x"}),
        ("compare_by_lbs", {"code": "bad"}),
    ],
    ids=["unknown-tool", "unknown-argument", "bad-value"],
)
def test_a_refused_call_uses_up_a_call(
    engine: Engine, seeded: sessionmaker[Session], name: str, arguments: dict[str, Any]
) -> None:
    async def script(client: Any) -> Any:
        return (
            await client.call_tool(name, arguments),
            await client.call_tool("list_operators", {}),
        )

    refused, next_call = in_process(engine, 1, script)

    assert refused.is_error
    assert "limit" not in error_text(refused).lower()
    assert "limit" in error_text(next_call).lower()


def test_an_unknown_argument_is_named_in_the_error(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    async def script(client: Any) -> Any:
        return await client.call_tool("compare_by_lbs", {"code": CODE_A, "extra_arg": "x"})

    assert "extra_arg" in error_text(in_process(engine, 10, script))


def test_a_tool_without_arguments_answers_when_none_are_sent(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    async def script(client: Any) -> Any:
        return await client.call_tool("list_operators")

    result = in_process(engine, 10, script)
    assert not result.is_error, result.content


# --- the catalogue's refusals keep their message over MCP -----------------------------------


@pytest.fixture
def invalid_newest(seeded: sessionmaker[Session]) -> int:
    """Berlin 6.6: a valid record in the old document, a newer one with an invalid body."""
    valid = Rec(BERLIN, "6.6", "Synthetic valid older 6.6", 2, ((CODE_A, "stated", None),))
    add(seeded, valid.body(), document=OLD_DOC, concept_key="6.6", committed_at=EARLY)
    body = {"operator": BERLIN, "number": "6.6", "title": INVALID_TITLE, "lbs": []}
    return add(seeded, body, document=NEW_DOC, concept_key="6.6",
               committed_at=EARLY + timedelta(days=1))  # fmt: skip


def test_the_tool_errors_carry_the_catalogue_messages(engine: Engine, invalid_newest: int) -> None:
    async def script(client: Any) -> Any:
        return (
            await client.call_tool("get_concept", {"operator_id": BERLIN, "number": "8.8"}),
            await client.call_tool("get_concept", {"operator_id": BERLIN, "number": "6.6"}),
        )

    missing, invalid = in_process(engine, 10, script)

    assert "no committed record" in error_text(missing)
    message = error_text(invalid)
    assert "invalid" in message.lower() and str(invalid_newest) in message
    assert INVALID_TITLE not in message


# --- the catalogue in process ---------------------------------------------------------------


def test_an_invalid_newest_record_is_an_error_even_with_an_older_valid_one(
    engine: Engine, invalid_newest: int
) -> None:
    """Ruling M16: the newest version decides; an older valid one is not served instead."""
    module = catalogue()
    with pytest.raises(module.InvalidRecord):
        module.get_concept(engine, BERLIN, "6.6")


@pytest.mark.parametrize(
    ("operator_id", "number"),
    [("x" * 64, "1"), (BERLIN, "9" * 32)],
    ids=["operator-64", "number-32"],
)
def test_get_concept_accepts_arguments_at_their_bound(
    engine: Engine, operator_id: str, number: str
) -> None:
    module = catalogue()
    with pytest.raises(module.ConceptNotFound):
        module.get_concept(engine, operator_id, number)


@pytest.mark.parametrize(
    ("operator_id", "number"),
    [("x" * 65, "1"), (BERLIN, "9" * 33)],
    ids=["operator-65", "number-33"],
)
def test_get_concept_refuses_arguments_one_past_their_bound(
    engine: Engine, operator_id: str, number: str
) -> None:
    module = catalogue()
    with pytest.raises(module.InvalidInput):
        module.get_concept(engine, operator_id, number)


def test_compare_by_lbs_sorts_by_operator_before_number(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    """Berlin 0.1 sorts before SachsenNetze 3-5 by number, after it by operator id."""
    early = Rec(BERLIN, "0.1", "Synthetic early number", 4, ((CODE_A, "stated", None),))
    add(seeded, early.body(), document=OLD_DOC, concept_key="0.1", committed_at=EARLY)

    concepts = catalogue().compare_by_lbs(engine, CODE_A)["concepts"]

    assert [(c["operator_id"], c["number"]) for c in concepts] == [
        (SACHSEN, "3-5"),
        (BERLIN, "0.1"),
        (BERLIN, "4.4"),
    ]


def test_compare_by_lbs_sorts_one_concept_s_versions_by_document(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Two versions of Berlin 7.7, the later document stored first: the order follows the
    document hash, not the insert order."""
    later = Rec(BERLIN, "7.7", "Synthetic 7.7 in document c", 3, ((CODE_A, "stated", None),))
    first = Rec(BERLIN, "7.7", "Synthetic 7.7 in document a", 2, ((CODE_A, "stated", None),))
    add(sessions, later.body(), document=NEW_DOC, concept_key="7.7", committed_at=EARLY)
    add(sessions, first.body(), document=OLD_DOC, concept_key="7.7",
        committed_at=EARLY + timedelta(days=1))  # fmt: skip

    concepts = catalogue().compare_by_lbs(engine, CODE_A)["concepts"]

    assert [c["citation"]["document"] for c in concepts] == [OLD_DOC, NEW_DOC]


@pytest.mark.parametrize("max_calls", [0, -1])
def test_a_call_limit_below_one_is_refused(max_calls: int) -> None:
    from mkc.mcp_server.limits import CallLimit

    with pytest.raises(ValueError):
        CallLimit(max_calls)
