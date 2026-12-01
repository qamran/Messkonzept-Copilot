"""Table messkonzept: the approved catalogue (MKC-30, features 41 and 43, decision 102).

Additive only (decision 48). One record per record key (document hash, concept key; unique,
decision 56). A committed record names its item and decision; an imported one (a restore)
has neither, so both are nullable.

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "messkonzept",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("document_hash", sa.Text(), nullable=False),
        sa.Column("concept_key", sa.Text(), nullable=False),
        sa.Column("body", postgresql.JSONB(), nullable=False),
        sa.Column("body_hash", sa.String(64), nullable=False),
        sa.Column("approved_by", sa.Text(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("item_id", sa.BigInteger(), sa.ForeignKey("item.id"), nullable=True),
        sa.Column("decision_id", sa.BigInteger(), sa.ForeignKey("review_decision.id"),
                  nullable=True),
        sa.Column("committed_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.UniqueConstraint("document_hash", "concept_key", name="uq_messkonzept_record_key"),
    )  # fmt: skip


def downgrade() -> None:
    op.drop_table("messkonzept")
