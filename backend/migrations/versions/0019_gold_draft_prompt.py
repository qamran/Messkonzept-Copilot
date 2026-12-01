"""Column gold_item.draft_prompt: the prompt a gold draft was made with (MKC-30.13, decision
102 (12)).

Additive only (decision 48): one nullable column. `mkc gold draft` stores its prompt version
(`gold_draft.v1`: the first with the operator's legend); drafts made before stay null, so a
draft with the legend can be told apart from one without.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("gold_item", sa.Column("draft_prompt", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("gold_item", "draft_prompt")
