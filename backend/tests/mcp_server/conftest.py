"""Fixtures for the MKC-54 tests (read-only MCP server, lane M).

The database is the throwaway `mkc_test_<random>` database that the root `db_url` fixture
creates on the Postgres server named by `DATABASE_URL` (in the lane: `mkc_lane_m`'s server);
`engine` migrates it to head and empties it, as `tests/catalogue/conftest.py` does. Nothing
here writes the lane database itself.

`shelf` seeds the catalogue: committed records (`tests.catalogue.shelf.seed`), the operator
rows the server reads names from (only operators with a committed record are listed, M10),
and the rows that are *not* committed records (a draft and a revision's earlier body) whose
titles must never reach a tool's output.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, Item, MesskonzeptRevision, Operator, Run
from tests.catalogue.conftest import engine, sessions  # noqa: F401  (fixtures)
from tests.catalogue.shelf import BERLIN, HASH, SACHSEN, Rec

QUIET = "quiet-netz"
"""An operator row with no committed record: not listed (ruling M10, as `/api/catalogue`)."""

OPERATORS = {
    BERLIN: "Stromnetz Berlin (synthetic row)",
    SACHSEN: "SachsenNetze (synthetic row)",
    QUIET: "Quiet Netz (synthetic row)",
}

DRAFT_TITLE = "Synthetic uncommitted draft title"
REVISED_TITLE = "Synthetic replaced earlier body title"
LISTED = sorted({BERLIN, SACHSEN})
"""The operators `list_operators` lists: those with a committed record (ruling M10)."""
DRAFT_CODE = "9991000000082"
"""A code only the draft carries: `compare_by_lbs` must find nothing for it."""

AT = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)


def seed_operators(maker: sessionmaker[Session]) -> None:
    with maker.begin() as session:
        for operator_id, name in OPERATORS.items():
            session.add(
                Operator(
                    id=operator_id,
                    name=name,
                    voltage_level="NS",
                    url=f"https://{operator_id}.example/messkonzepte",
                )
            )


def seed_uncommitted(maker: sessionmaker[Session], record_id: int) -> None:
    """A draft that was never approved (Berlin 9.9, code `DRAFT_CODE`) and an earlier body
    of the committed record `record_id` in `messkonzept_revision`."""
    draft_body = Rec(BERLIN, "9.9", DRAFT_TITLE, 7, ((DRAFT_CODE, "stated", None),)).body()
    with maker.begin() as session:
        run = Run(state="awaiting_approval")
        session.add(run)
        session.flush()
        item = Item(run_id=run.id, concept_key="9.9", document_hash=HASH[BERLIN], task={},
                    state="awaiting_approval")  # fmt: skip
        session.add(item)
        session.flush()
        session.add(Draft(document_hash=HASH[BERLIN], concept_key="9.9", item_id=item.id,
                          body=draft_body))  # fmt: skip
        earlier = dict(draft_body, title=REVISED_TITLE, number="4.4")
        session.add(
            MesskonzeptRevision(
                record_id=record_id,
                body=earlier,
                body_hash="e" * 64,
                approved_by="user_synthetic_approver",
                approved_at=AT,
                committed_at=AT,
                revised_by="user_synthetic_reviser",
            )
        )


@pytest.fixture
def seeded(sessions: sessionmaker[Session]) -> sessionmaker[Session]:  # noqa: F811
    """Dataset A of `tests.catalogue.shelf` committed, the operator rows, a draft and a
    revision row."""
    from tests.catalogue.shelf import DATASET_A, seed

    ids = seed(sessions, DATASET_A)
    seed_operators(sessions)
    seed_uncommitted(sessions, ids[0])
    return sessions
