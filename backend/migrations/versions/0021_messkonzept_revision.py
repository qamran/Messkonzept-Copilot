"""Table messkonzept_revision: the earlier bodies of revised catalogue records (MKC-288,
decisions 139 and 140).

Additive only (decision 48). A revision updates the `messkonzept` row in place (one row per
record key, decision 56) and first copies the replaced row here, with who revised it and
when. Nothing is deleted. `item_id` and `decision_id` are nullable: an imported record has
neither.

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "messkonzept_revision",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("record_id", sa.BigInteger(), sa.ForeignKey("messkonzept.id"), nullable=False),
        sa.Column("body", postgresql.JSONB(), nullable=False),
        sa.Column("body_hash", sa.String(64), nullable=False),
        sa.Column("approved_by", sa.Text(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("item_id", sa.BigInteger(), sa.ForeignKey("item.id"), nullable=True),
        sa.Column("decision_id", sa.BigInteger(), sa.ForeignKey("review_decision.id"),
                  nullable=True),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revised_by", sa.Text(), nullable=False),
        sa.Column("revised_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
    )  # fmt: skip
    op.create_index("ix_messkonzept_revision_record_id", "messkonzept_revision", ["record_id"])


def downgrade() -> None:
    op.drop_index("ix_messkonzept_revision_record_id", table_name="messkonzept_revision")
    op.drop_table("messkonzept_revision")
