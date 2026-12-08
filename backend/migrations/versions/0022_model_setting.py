"""Table model_setting: the "Models and prompts" page's stored versions (MKC-595.14, issue
#609, decision 287).

Additive only (decision 48). One append-only row per version: a role's model (`kind` role,
`value` {provider, model, price?}) or a prompt's editable part (`kind` prompt, `value`
{part, text}), with who changed it, when and why. A reset is a row with `reset` true and no
value: it points back to the file default. No row is ever updated or deleted.

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "model_setting",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=True),
        sa.Column("reset", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.CheckConstraint("kind in ('role', 'prompt')", name="ck_model_setting_kind"),
    )  # fmt: skip
    op.create_index("ix_model_setting_kind_key", "model_setting", ["kind", "key"])


def downgrade() -> None:
    op.drop_index("ix_model_setting_kind_key", table_name="model_setting")
    op.drop_table("model_setting")
