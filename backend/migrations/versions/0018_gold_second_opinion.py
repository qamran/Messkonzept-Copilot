"""Columns gold_item.second_payload, second_drafted_by: a second gold drafter's reading
(MKC-30.12, decision 102 (11)).

Additive only (decision 48): two nullable columns. A drafted item may hold one second opinion,
another drafter's payload, shown as hints in the review page's Gold check; it never replaces
`payload`, `drafted_by` or `verified_by`. A blind label holds none, and the two columns are
set together.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("gold_item", sa.Column("second_payload", postgresql.JSONB(), nullable=True))
    op.add_column("gold_item", sa.Column("second_drafted_by", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_gold_item_second_opinion",
        "gold_item",
        "(second_payload IS NULL) = (second_drafted_by IS NULL)"
        " AND (NOT blind OR second_payload IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_gold_item_second_opinion", "gold_item", type_="check")
    op.drop_column("gold_item", "second_drafted_by")
    op.drop_column("gold_item", "second_payload")
