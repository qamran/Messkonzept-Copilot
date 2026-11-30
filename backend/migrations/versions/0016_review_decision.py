"""Table review_decision: the human decisions on queued drafts (MKC-29, decision 99).

Additive only (decision 48). One row per successful decision, keyed by the request's
idempotency key (unique): a replay with the same key reads the stored answer. `decided_by`
holds the Clerk user id (`sub`) only, never a name or an e-mail address.

Revision ID: 0016
Revises: 0015
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "review_decision",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("draft_id", sa.BigInteger(), sa.ForeignKey("draft.id"), nullable=False),
        sa.Column("item_id", sa.BigInteger(), sa.ForeignKey("item.id"), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("body_hash", sa.String(64), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("response", postgresql.JSONB(), nullable=False),
        sa.Column("decided_by", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
    )  # fmt: skip
    op.create_index(
        "ix_review_decision_idempotency_key", "review_decision", ["idempotency_key"], unique=True
    )
    op.create_index("ix_review_decision_draft_id", "review_decision", ["draft_id"])


def downgrade() -> None:
    op.drop_index("ix_review_decision_draft_id", table_name="review_decision")
    op.drop_index("ix_review_decision_idempotency_key", table_name="review_decision")
    op.drop_table("review_decision")
