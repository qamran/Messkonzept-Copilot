"""MKC-54, coordinator rulings M10, M12 and M13 (development agent's red tests).

- M10: an operator with a committed record but no `operator` row is still listed (the
  catalogue names it, as `/api/catalogue` does), with no name, voltage level or url.
- M12: one operator, one concept number, several documents: `get_concept` returns the record
  of the newest committed document (by `committed_at`) and counts the others in
  `other_versions`; `compare_by_lbs` lists every version with its own citation.
- M13: a committed record whose stored body is not a `MesskonzeptDraft` (decision 141) is left
  out of `list_operators`' counts and `compare_by_lbs`; `get_concept` on it raises
  `InvalidRecord` (a `LookupError`) that names the record and sends no body text.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.catalogue.shelf import (
    B11,
    BERLIN,
    CODE_A,
    CODE_B,
    CODE_F,
    MA2_F,
    MUSTER,
    Rec,
    seed,
)

OLD_DOC = "a" * 64
NEW_DOC = "c" * 64
EARLY = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
INVALID_TITLE = "Synthetic invalid stored body title"


def tools() -> Any:
    from mkc.mcp_server import catalogue

    return catalogue


def add(
    maker: sessionmaker[Session],
    body: dict[str, Any],
    *,
    document: str,
    concept_key: str,
    committed_at: datetime,
) -> int:
    with maker.begin() as session:
        row = Messkonzept(
            document_hash=document,
            concept_key=concept_key,
            body=body,
            body_hash=body_hash(body),
            approved_by="user_synthetic_approver",
            approved_at=committed_at,
            committed_at=committed_at,
        )
        session.add(row)
        session.flush()
        return row.id


# --- M10: a record's operator without an operator row ---------------------------------------


def test_an_operator_without_an_operator_row_is_listed_without_its_details(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    seed(seeded, [MA2_F])

    by_id = {row["id"]: row for row in tools().list_operators(engine)["operators"]}

    assert by_id[MUSTER] == {
        "id": MUSTER,
        "name": None,
        "voltage_level": None,
        "url": None,
        "concepts": 1,
    }


# --- M12: one concept number in several documents -------------------------------------------


@pytest.fixture
def versions(sessions: sessionmaker[Session]) -> sessionmaker[Session]:
    """Berlin 1.1 in two documents: the old one committed first, with another title."""
    old = Rec(BERLIN, "1.1", "Synthetic older edition of 1.1", 2, ((CODE_B, "stated", None),))
    new = Rec(BERLIN, "1.1", B11.title, 3, ((CODE_B, "inferred", None),))
    add(sessions, old.body(), document=OLD_DOC, concept_key="1.1", committed_at=EARLY)
    add(sessions, new.body(), document=NEW_DOC, concept_key="1.1",
        committed_at=EARLY + timedelta(days=1))  # fmt: skip
    return sessions


def test_get_concept_returns_the_newest_document_and_counts_the_others(
    engine: Engine, versions: sessionmaker[Session]
) -> None:
    result = tools().get_concept(engine, BERLIN, "1.1")

    assert result["title"] == B11.title
    assert result["citation"] == {"document": NEW_DOC, "page": 3}
    assert result["lbs"] == [{"code": CODE_B, "provenance": "inferred", "condition": None}]
    assert result["other_versions"] == 1


def test_get_concept_newest_is_by_commit_time_not_by_insert_order(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    newer = Rec(BERLIN, "2.2", "Synthetic newer by commit time", 4)
    older = Rec(BERLIN, "2.2", "Synthetic older by commit time", 5)
    add(sessions, newer.body(), document=NEW_DOC, concept_key="2.2",
        committed_at=EARLY + timedelta(days=2))  # fmt: skip
    add(sessions, older.body(), document=OLD_DOC, concept_key="2.2", committed_at=EARLY)

    result = tools().get_concept(engine, BERLIN, "2.2")

    assert result["title"] == newer.title
    assert result["citation"] == {"document": NEW_DOC, "page": 4}
    assert result["other_versions"] == 1


def test_a_single_version_has_no_other_versions(
    engine: Engine, seeded: sessionmaker[Session]
) -> None:
    assert tools().get_concept(engine, BERLIN, "1.1")["other_versions"] == 0


def test_compare_by_lbs_lists_every_version_with_its_own_citation(
    engine: Engine, versions: sessionmaker[Session]
) -> None:
    concepts = tools().compare_by_lbs(engine, CODE_B)["concepts"]

    assert [(c["number"], c["provenance"], c["citation"]) for c in concepts] == [
        ("1.1", "stated", {"document": OLD_DOC, "page": 2}),
        ("1.1", "inferred", {"document": NEW_DOC, "page": 3}),
    ]


# --- M13: an invalid stored body ------------------------------------------------------------


@pytest.fixture
def invalid(seeded: sessionmaker[Session]) -> int:
    """Berlin 5.5 committed with a body that is not a `MesskonzeptDraft` (no meters, no
    source) but names the operator, a title and CODE_A."""
    body = {
        "operator": BERLIN,
        "number": "5.5",
        "title": INVALID_TITLE,
        "lbs": [{"code": CODE_A, "provenance": "stated", "condition": None}],
    }
    return add(seeded, body, document=NEW_DOC, concept_key="5.5", committed_at=EARLY)


def test_an_invalid_record_is_not_counted(engine: Engine, invalid: int) -> None:
    by_id = {row["id"]: row for row in tools().list_operators(engine)["operators"]}

    assert by_id[BERLIN]["concepts"] == 4


def test_an_invalid_record_is_not_compared(engine: Engine, invalid: int) -> None:
    result = tools().compare_by_lbs(engine, CODE_A)

    assert [c["number"] for c in result["concepts"]] == ["3-5", "4.4"]  # by operator id
    assert INVALID_TITLE not in str(result)


def test_get_concept_of_an_invalid_record_is_a_named_error_without_the_body(
    engine: Engine, invalid: int
) -> None:
    catalogue = tools()
    with pytest.raises(catalogue.InvalidRecord) as caught:
        catalogue.get_concept(engine, BERLIN, "5.5")

    message = str(caught.value)
    assert "invalid" in message.lower()
    assert str(invalid) in message
    assert INVALID_TITLE not in message and CODE_A not in message
    assert issubclass(catalogue.InvalidRecord, LookupError)


def test_a_body_that_is_not_an_object_is_invalid_too(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    seed(sessions, [MA2_F])
    add(sessions, ["not", "an", "object"], document=OLD_DOC,  # type: ignore[arg-type]
        concept_key="A-3", committed_at=EARLY)  # fmt: skip

    rows = tools().list_operators(engine)["operators"]
    assert [(row["id"], row["concepts"]) for row in rows] == [(MUSTER, 1)]
    assert [c["number"] for c in tools().compare_by_lbs(engine, CODE_F)["concepts"]] == ["A-2"]


def test_other_versions_counts_an_invalid_older_record_too(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Ruling M18: `other_versions` counts every committed record of the same operator and
    number, valid or not; the newest (valid) one is served."""
    add(sessions, {"operator": BERLIN, "number": "6.6"}, document=OLD_DOC, concept_key="6.6",
        committed_at=EARLY)  # fmt: skip
    newest = Rec(BERLIN, "6.6", "Synthetic valid newest of 6.6", 8)
    add(sessions, newest.body(), document=NEW_DOC, concept_key="6.6",
        committed_at=EARLY + timedelta(days=1))  # fmt: skip

    result = tools().get_concept(engine, BERLIN, "6.6")

    assert result["title"] == newest.title
    assert result["other_versions"] == 1
