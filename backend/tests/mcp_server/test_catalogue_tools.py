"""MKC-54 (feature 76, rulings M1 and M4): the three read-only catalogue tools, in process.

The tools live in `mkc.mcp_server.catalogue` (no `mcp` import there, so these tests need no
SDK); `mkc mcp serve` wraps them (tested over stdio in `test_stdio_server.py`).

Assumed interface (the development agent may rename it with a reason in the PR body):

- `list_operators(engine) -> {"operators": [{"id", "name", "voltage_level", "url",
  "concepts"}]}`: every operator with at least one committed record (ruling M10, as
  `/api/catalogue`), sorted by id; `concepts` counts its committed records.
- `get_concept(engine, operator_id, number) -> {"operator_id", "number", "title", "lbs":
  [{"code", "provenance", "condition"}], "citation": {"document", "page"}, "data_notice"}`;
  `ConceptNotFound` (a `LookupError`) when no committed record matches.
- `compare_by_lbs(engine, code) -> {"code", "concepts": [{"operator_id", "number", "title",
  "provenance", "condition", "citation": {...}}], "data_notice"}`, sorted by operator id,
  then number; an unknown valid code gives an empty list.
- `InvalidInput` (a `ValueError`) for a bad argument: an LBS code is exactly 13 ASCII
  digits; every string is non-empty and bounded.
- `read_only_session(engine)`: a context manager yielding a `Session` in a read-only
  transaction; every tool reads through it.

A citation's `document` is the record's `document_hash` column (as the advisor and the
catalogue API cite), never the body's `source.document`; `page` is the body's
`source.page`. `data_notice` says the record text is data, not instructions (M4).
"""

import json
import re
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, event, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.base import Base
from tests.catalogue.shelf import (
    B1,
    B11,
    B21,
    B44,
    BERLIN,
    BODY_DOC,
    CODE_A,
    CODE_B,
    CODE_C,
    CONDITION,
    HASH,
    S1,
    S35,
    SACHSEN,
)
from tests.mcp_server.conftest import (
    DRAFT_CODE,
    DRAFT_TITLE,
    LISTED,
    OPERATORS,
    QUIET,
    REVISED_TITLE,
)


def tools() -> Any:
    from mkc.mcp_server import catalogue

    return catalogue


def dump(result: Any) -> str:
    return json.dumps(result, default=str)


def assert_notice(result: dict[str, Any]) -> None:
    notice = result["data_notice"].lower()
    assert "data" in notice and "instruction" in notice, result["data_notice"]


# --- list_operators -------------------------------------------------------------------------


def test_list_operators_lists_every_operator_with_a_committed_record_and_its_count(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    result = tools().list_operators(engine)

    rows = result["operators"]
    assert [row["id"] for row in rows] == LISTED  # ruling M10: no QUIET
    by_id = {row["id"]: row for row in rows}
    for operator_id in LISTED:
        name = OPERATORS[operator_id]
        assert by_id[operator_id]["name"] == name
        assert by_id[operator_id]["url"] == f"https://{operator_id}.example/messkonzepte"
        assert by_id[operator_id]["voltage_level"] == "NS"
    # The draft (Berlin 9.9) and the revision row are not committed records.
    assert by_id[BERLIN]["concepts"] == 4
    assert by_id[SACHSEN]["concepts"] == 2
    assert QUIET not in by_id


def test_list_operators_on_an_empty_catalogue_is_empty(engine: Engine) -> None:
    assert tools().list_operators(engine)["operators"] == []


# --- get_concept ----------------------------------------------------------------------------


def test_get_concept_returns_the_record_with_its_citation(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    result = tools().get_concept(engine, BERLIN, "1.1")

    assert result["operator_id"] == BERLIN
    assert result["number"] == "1.1"
    assert result["title"] == B11.title
    assert result["lbs"] == [
        {"code": CODE_B, "provenance": "stated", "condition": None},
        {"code": CODE_C, "provenance": "stated", "condition": CONDITION},
    ]
    assert result["citation"] == {"document": HASH[BERLIN], "page": B11.page}
    assert BODY_DOC not in dump(result)
    assert_notice(result)


def test_get_concept_keeps_an_inferred_code_inferred(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    result = tools().get_concept(engine, SACHSEN, "3-5")

    assert result["lbs"] == [{"code": CODE_A, "provenance": "inferred", "condition": None}]
    assert result["citation"] == {"document": HASH[SACHSEN], "page": S35.page}


def test_get_concept_never_sends_the_approver(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    text_out = dump(tools().get_concept(engine, BERLIN, "4.4"))

    assert "approved_by" not in text_out
    assert "user_synthetic_approver" not in text_out


def test_get_concept_of_a_draft_only_concept_is_not_found(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    catalogue = tools()
    with pytest.raises(catalogue.ConceptNotFound):
        catalogue.get_concept(engine, BERLIN, "9.9")
    assert issubclass(catalogue.ConceptNotFound, LookupError)


def test_get_concept_reads_the_current_body_not_the_revision(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    result = tools().get_concept(engine, BERLIN, "4.4")

    assert result["title"] == B44.title
    assert REVISED_TITLE not in dump(result)


def test_get_concept_of_an_unknown_operator_is_not_found(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    catalogue = tools()
    with pytest.raises(catalogue.ConceptNotFound):
        catalogue.get_concept(engine, "no-such-operator", "1")


# --- compare_by_lbs -------------------------------------------------------------------------


def test_compare_by_lbs_lists_each_concept_with_its_own_provenance_and_citation(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    result = tools().compare_by_lbs(engine, CODE_A)

    assert result["code"] == CODE_A
    assert result["concepts"] == [
        # Sorted by operator id: "sachsennetze" < "stromnetz-berlin".
        {
            "operator_id": SACHSEN,
            "number": "3-5",
            "title": S35.title,
            "provenance": "inferred",
            "condition": None,
            "citation": {"document": HASH[SACHSEN], "page": S35.page},
        },
        {
            "operator_id": BERLIN,
            "number": "4.4",
            "title": B44.title,
            "provenance": "stated",
            "condition": None,
            "citation": {"document": HASH[BERLIN], "page": B44.page},
        },
    ]
    assert_notice(result)


def test_compare_by_lbs_sorts_by_operator_then_number(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    result = tools().compare_by_lbs(engine, CODE_B)

    assert [(c["operator_id"], c["number"], c["provenance"]) for c in result["concepts"]] == [
        (BERLIN, B11.number, "stated"),
        (BERLIN, B21.number, "inferred"),
    ]


def test_compare_by_lbs_keeps_the_condition(engine: Engine, seeded: sessionmaker[Session]) -> None:
    result = tools().compare_by_lbs(engine, CODE_C)

    assert [(c["number"], c["condition"]) for c in result["concepts"]] == [("1.1", CONDITION)]


def test_compare_by_lbs_ignores_drafts_and_unknown_codes(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    catalogue = tools()

    assert catalogue.compare_by_lbs(engine, DRAFT_CODE)["concepts"] == []
    assert catalogue.compare_by_lbs(engine, "9991999999999")["concepts"] == []
    text_out = dump(catalogue.compare_by_lbs(engine, CODE_A))
    assert DRAFT_TITLE not in text_out and REVISED_TITLE not in text_out


# --- strict inputs (M4) ---------------------------------------------------------------------

BAD_CODES = [
    "999100000001",  # 12 digits
    "99910000000170",  # 14 digits
    "999100000001X",  # a letter
    "9991000000017\n",  # a trailing newline
    " 9991000000017",  # a leading space
    "٩٩٩١٠٠٠٠٠٠٠١٧",  # 13 Arabic-Indic digits: not ASCII
    "",
    9991000000017,  # not a string
    None,
]


@pytest.mark.parametrize("code", BAD_CODES, ids=repr)
def test_compare_by_lbs_refuses_anything_but_13_ascii_digits(engine: Engine, code: Any) -> None:
    catalogue = tools()
    with pytest.raises(catalogue.InvalidInput):
        catalogue.compare_by_lbs(engine, code)
    assert issubclass(catalogue.InvalidInput, ValueError)


@pytest.mark.parametrize(
    ("operator_id", "number"),
    [
        ("x" * 10_000, "1"),
        (BERLIN, "1" * 10_000),
        ("", "1"),
        (BERLIN, ""),
        (42, "1"),
        (BERLIN, 1),
        (None, "1"),
    ],
    ids=["long-operator", "long-number", "empty-operator", "empty-number", "int-operator",
         "int-number", "none-operator"],
)  # fmt: skip
def test_get_concept_refuses_bad_arguments(engine: Engine, operator_id: Any, number: Any) -> None:
    catalogue = tools()
    with pytest.raises(catalogue.InvalidInput):
        catalogue.get_concept(engine, operator_id, number)


# --- read-only sessions (M1) ----------------------------------------------------------------


def test_a_write_in_a_read_only_session_fails(engine: Engine) -> None:
    with (
        pytest.raises(DBAPIError, match="read-only transaction"),
        tools().read_only_session(engine) as session,
    ):
        assert session.execute(text("show transaction_read_only")).scalar() == "on"
        session.execute(
            text(
                "insert into operator (id, name, voltage_level, url)"
                " values ('written', 'written', 'NS', 'https://written.example')"
            )
        )
    with engine.connect() as conn:
        assert conn.execute(text("select count(*) from operator")).scalar() == 0


def test_a_write_after_a_read_in_a_read_only_session_fails(engine: Engine) -> None:
    """The read-only mode holds for the whole session, not only its first statement."""
    with (
        pytest.raises(DBAPIError, match="read-only transaction"),
        tools().read_only_session(engine) as session,
    ):
        session.execute(text("select 1"))
        session.execute(text("delete from messkonzept"))


def _tables() -> set[str]:
    return set(Base.metadata.tables)


@pytest.fixture
def statements(engine: Engine) -> Iterator[list[tuple[str, str]]]:
    """Every SELECT the tools send, with the transaction's `transaction_read_only` value
    read on the same connection right after it."""
    seen: list[tuple[str, str]] = []

    def after(conn: Any, cursor: Any, statement: str, *_args: Any) -> None:
        if not statement.lstrip().lower().startswith("select"):
            return
        with cursor.connection.cursor() as probe:
            probe.execute("show transaction_read_only")
            seen.append((statement, probe.fetchone()[0]))

    event.listen(engine, "after_cursor_execute", after)
    try:
        yield seen
    finally:
        event.remove(engine, "after_cursor_execute", after)


def _call_every_tool(engine: Engine) -> None:
    catalogue = tools()
    catalogue.list_operators(engine)
    catalogue.get_concept(engine, BERLIN, B1.number)
    catalogue.compare_by_lbs(engine, CODE_A)


def test_every_tool_reads_in_a_read_only_transaction(
    engine: Engine, seeded: sessionmaker[Session], statements: list[tuple[str, str]]
) -> None:
    _call_every_tool(engine)

    assert statements, "the tools sent no SELECT"
    assert [mode for _sql, mode in statements] == ["on"] * len(statements), statements


def test_the_tools_read_only_the_catalogue_and_the_operator_table(
    engine: Engine, seeded: sessionmaker[Session], statements: list[tuple[str, str]]
) -> None:
    """Confused deputy (M5): the server acts with its own DB credentials, so it reads the
    approved records and the operator rows and no other table."""
    _call_every_tool(engine)

    assert statements, "the tools sent no SELECT"
    others = _tables() - {"messkonzept", "operator"}
    for sql, _mode in statements:
        named = {t for t in others if re.search(rf"\b{re.escape(t)}\b", sql)}
        assert not named, (named, sql)


def test_the_tools_write_nothing(engine: Engine, seeded: sessionmaker[Session]) -> None:
    def counts() -> dict[str, int]:
        with engine.connect() as conn:
            return {
                t: conn.execute(text(f"select count(*) from {t}")).scalar_one()
                for t in ("messkonzept", "operator", "draft", "messkonzept_revision")
            }

    before = counts()
    _call_every_tool(engine)
    assert counts() == before


def test_an_unknown_concept_number_of_a_known_operator_is_not_found(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    catalogue = tools()
    with pytest.raises(catalogue.ConceptNotFound):
        catalogue.get_concept(engine, SACHSEN, "7")
    assert catalogue.get_concept(engine, SACHSEN, S1.number)["lbs"] == []
