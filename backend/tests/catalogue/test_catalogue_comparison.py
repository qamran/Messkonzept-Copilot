"""MKC-41 (feature 59): `GET /api/catalogue/comparison`, the approved concepts side by side by
LBS code ("Berlin 4.4 ≈ SachsenNetze 3-5", rows from the data, never hard-coded).

Pinned response (the test agent's red tests; fixtures in `shelf.py`; access, read-only and
no-model rules in `test_catalogue_api.py`):

- `{"operators": [...], "rows": [...], "no_lbs": [...]}`.
- `operators`: the operator ids the rows' columns name, sorted; every operator that has a
  record is in it (a fictional third operator too: it comes from the data, not a config).
- `rows`: one row per distinct LBS code of the committed records, sorted by code:
  `{"code", "by_operator": {operator_id: [entry, ...]}}`. An operator is a key only when one
  of its concepts carries the code. Entry: `record_id`, `concept_key`, `number`, `title`,
  `document` (the record's `document_hash` column), `page` (the body's `source.page`),
  `provenance` (`stated` or `inferred`, of this concept's code: never the row's) and
  `condition` (the LBS entry's, or null). A concept with two codes is in both rows. The order
  of entries inside a cell is not pinned.
- `no_lbs`: the concepts without an LBS code, listed apart, never dropped: `operator_id`,
  `record_id`, `concept_key`, `number`, `title`, `document`, `page`.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.advisor.test_rules_api import user
from tests.catalogue import shelf
from tests.catalogue.shelf import (
    B1,
    B11,
    B21,
    B21_F,
    B44,
    B44_G,
    BERLIN,
    CODE_A,
    CODE_B,
    CODE_C,
    CODE_D,
    CODE_F,
    CODE_G,
    CODE_H,
    COMPARISON,
    CONDITION,
    DATASET_A,
    DATASET_B,
    HASH,
    MA2_F,
    MUSTER,
    S1,
    S35,
    S35_H,
    SACHSEN,
    Rec,
    seed,
)


@pytest.fixture
def api(engine: Engine) -> TestClient:
    return shelf.client()


def comparison(api: TestClient) -> Any:
    response = api.get(COMPARISON, headers=user())
    assert response.status_code == 200, response.text
    return response.json()


Cell = set[tuple[str, str, str, int, str, str | None]]
"""One operator's entries of a row: (number, title, document, page, provenance, condition)."""


def entry(rec: Rec, code: str) -> tuple[str, str, str, int, str, str | None]:
    [(provenance, condition)] = [(p, c) for k, p, c in rec.lbs if k == code]
    return rec.number, rec.title, HASH[rec.operator], rec.page, provenance, condition


def cells(row: dict[str, Any]) -> dict[str, Cell]:
    return {
        operator: {
            (e["number"], e["title"], e["document"], e["page"], e["provenance"], e["condition"])
            for e in entries
        }
        for operator, entries in row["by_operator"].items()
    }


def rows_by_code(body: Any) -> dict[str, dict[str, Cell]]:
    return {row["code"]: cells(row) for row in body["rows"]}


def test_comparison_groups_by_lbs(api: TestClient, sessions: sessionmaker[Session]) -> None:
    """The backlog's named test. Dataset A covers: the Berlin 4.4 ≈ SachsenNetze 3-5 row (one
    code stated by one operator, inferred by the other: both markers kept), a concept with two
    codes (in two rows), two concepts of one operator sharing a code, rows with one operator
    only, and a concept without a code (listed apart)."""
    ids = dict(zip(DATASET_A, seed(sessions, DATASET_A), strict=True))

    body = comparison(api)

    assert [row["code"] for row in body["rows"]] == [CODE_A, CODE_B, CODE_C, CODE_D]
    assert rows_by_code(body) == {
        CODE_A: {BERLIN: {entry(B44, CODE_A)}, SACHSEN: {entry(S35, CODE_A)}},
        CODE_B: {BERLIN: {entry(B11, CODE_B), entry(B21, CODE_B)}},
        CODE_C: {BERLIN: {entry(B11, CODE_C)}},
        CODE_D: {BERLIN: {entry(B1, CODE_D)}},
    }
    [row_a] = [row for row in body["rows"] if row["code"] == CODE_A]
    [berlin_44] = row_a["by_operator"][BERLIN]
    [sachsen_35] = row_a["by_operator"][SACHSEN]
    assert (berlin_44["provenance"], sachsen_35["provenance"]) == ("stated", "inferred")
    assert (berlin_44["record_id"], berlin_44["concept_key"]) == (ids[B44], "4.4")
    assert (sachsen_35["record_id"], sachsen_35["concept_key"]) == (ids[S35], "3-5")
    [row_c] = [row for row in body["rows"] if row["code"] == CODE_C]
    assert row_c["by_operator"][BERLIN][0]["condition"] == CONDITION
    assert {BERLIN, SACHSEN} <= set(body["operators"])
    assert body["operators"] == sorted(body["operators"])
    [apart] = body["no_lbs"]
    assert apart == {
        "operator_id": SACHSEN, "record_id": ids[S1], "concept_key": S1.concept_key,
        "number": S1.number, "title": S1.title, "document": HASH[SACHSEN], "page": S1.page,
        # MKC-595: every entry now carries `source_url` (test_catalogue_documents.py pins it).
        "source_url": apart.get("source_url", "missing"),
    }  # fmt: skip


def test_rows_follow_the_data_never_a_fixed_pairing(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    """Other data, other rows: 4.4 and 3-5 now share no code, Berlin 2.1 pairs with a
    fictional third operator, and that operator is a column because the data names it."""
    seed(sessions, DATASET_B)

    body = comparison(api)

    assert rows_by_code(body) == {
        CODE_F: {BERLIN: {entry(B21_F, CODE_F)}, MUSTER: {entry(MA2_F, CODE_F)}},
        CODE_G: {BERLIN: {entry(B44_G, CODE_G)}},
        CODE_H: {SACHSEN: {entry(S35_H, CODE_H)}},
    }
    assert MUSTER in body["operators"]
    assert CODE_A not in str(body)
    assert body["no_lbs"] == []


def test_every_row_matches_the_stored_records(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    """Each row's codes are exactly the stored codes, and each entry's concept carries that
    code with that provenance: nothing added, nothing dropped."""
    seed(sessions, DATASET_A)
    by_key = {(rec.operator, rec.number): rec for rec in DATASET_A}

    body = comparison(api)

    stored = {code for rec in DATASET_A for code, _p, _c in rec.lbs}
    assert {row["code"] for row in body["rows"]} == stored
    shown = 0
    for row in body["rows"]:
        for operator, entries in row["by_operator"].items():
            assert entries, f"an empty cell for {operator} in {row['code']}"
            for e in entries:
                rec = by_key[(operator, e["number"])]
                assert (row["code"], e["provenance"], e["condition"]) in set(rec.lbs)
                shown += 1
    assert shown == sum(len(rec.lbs) for rec in DATASET_A)


def test_one_operator_alone_gives_rows_without_a_partner(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    """Ruling 5: today only Berlin has records; no partner is invented."""
    seed(sessions, [B44, B11, B1])

    body = comparison(api)

    assert [row["code"] for row in body["rows"]] == [CODE_A, CODE_B, CODE_C, CODE_D]
    for row in body["rows"]:
        assert set(row["by_operator"]) == {BERLIN}
    assert BERLIN in body["operators"]
    assert body["no_lbs"] == []
