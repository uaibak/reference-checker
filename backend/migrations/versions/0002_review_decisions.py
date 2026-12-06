"""review decisions

Revision ID: 0002_review_decisions
Revises: 0001_initial
Create Date: 2026-12-06
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_review_decisions"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "review_decisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "reference_id",
            sa.Integer(),
            sa.ForeignKey("references.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source", sa.String(32)),
        sa.Column(
            "candidate_id",
            sa.Integer(),
            sa.ForeignKey("candidate_records.id", ondelete="SET NULL"),
        ),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("reviewer", sa.String(128)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("review_decisions")
