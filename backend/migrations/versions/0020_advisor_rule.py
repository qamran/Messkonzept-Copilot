"""Table advisor_rule: the advisor's rule table (MKC-37, features 53 and 54, decisions 108
to 110).

Additive only (decision 48). One row per rule id; `status` is one of the four statuses of
new ruling 1. Derived rows are written by `mkc advisor rules sync` from the environment's own
catalogue, drafted rows from `backend/data/rules.yaml`; only a signed-in admin makes a row
`human_verified` or sends one back to review.

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "advisor_rule",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("concept_key", sa.Text(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("body", postgresql.JSONB(), nullable=False),
        sa.Column("provenance", postgresql.JSONB(), nullable=False),
        sa.Column("verified_by", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("edited", sa.Boolean(), nullable=False),
        sa.Column("review_requested_by", sa.Text(), nullable=True),
        sa.Column("review_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_reason", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.CheckConstraint(
            "status IN ('derived', 'machine_verified', 'needs_review', 'human_verified')",
            name="ck_advisor_rule_status",
        ),
    )  # fmt: skip


def downgrade() -> None:
    op.drop_table("advisor_rule")
