"""Table decision_check: the review queue's stored decision checks (MKC-617, decision 293).

Additive only (decision 48). One row per check result: `key` is the sha256 of the check's
kind, the decision backend, the `decide` role's model setting and the exact input (the draft
and its region's text), so an edited draft or a new model is checked again and an old row is
never wrong, only unused. `result` is the check's answer ({"priority": x} or
{"flagged": ... or null}). A failed check is never stored.

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "decision_check",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
    )  # fmt: skip


def downgrade() -> None:
    op.drop_table("decision_check")
