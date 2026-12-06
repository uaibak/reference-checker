"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-06
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "references",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reference_number", sa.String(32)),
        sa.Column("original_citation", sa.Text(), nullable=False),
        sa.Column("source_file", sa.String(255)),
        sa.Column("batch_id", sa.String(64)),
        sa.Column("authors", sa.JSON()),
        sa.Column("first_author", sa.String(255)),
        sa.Column("year", sa.String(16)),
        sa.Column("title", sa.Text()),
        sa.Column("journal", sa.Text()),
        sa.Column("volume", sa.String(64)),
        sa.Column("issue", sa.String(64)),
        sa.Column("pages", sa.String(64)),
        sa.Column("doi", sa.String(255)),
        sa.Column("publication_type", sa.String(64)),
        sa.Column("parsing_confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("parse_notes", sa.JSON()),
        sa.Column("review_notes", sa.Text()),
        sa.Column("manual_combined_status", sa.String(128)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_references_batch_id", "references", ["batch_id"])

    op.create_table(
        "verification_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="PENDING"),
        sa.Column("sources", sa.JSON()),
        sa.Column("total_references", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processed_references", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_reference_id", sa.Integer()),
        sa.Column("current_stage", sa.String(64)),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "run_references",
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("verification_runs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "reference_id",
            sa.Integer(),
            sa.ForeignKey("references.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    op.create_table(
        "search_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("verification_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reference_id",
            sa.Integer(),
            sa.ForeignKey("references.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("strategy", sa.String(64), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("url", sa.Text()),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column("retries", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("result_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("raw_excerpt", sa.Text()),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_attempts_run_ref",
        "search_attempts",
        ["run_id", "reference_id"],
    )

    op.create_table(
        "candidate_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "attempt_id",
            sa.Integer(),
            sa.ForeignKey("search_attempts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("verification_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reference_id",
            sa.Integer(),
            sa.ForeignKey("references.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("record_id", sa.String(128)),
        sa.Column("title", sa.Text()),
        sa.Column("authors", sa.JSON()),
        sa.Column("year", sa.String(16)),
        sa.Column("journal", sa.Text()),
        sa.Column("volume", sa.String(64)),
        sa.Column("issue", sa.String(64)),
        sa.Column("pages", sa.String(64)),
        sa.Column("doi", sa.String(255)),
        sa.Column("citation_count", sa.Integer()),
        sa.Column("url", sa.Text()),
        sa.Column("raw_record", sa.Text()),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_candidates_run_ref",
        "candidate_records",
        ["run_id", "reference_id"],
    )

    op.create_table(
        "match_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("verification_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reference_id",
            sa.Integer(),
            sa.ForeignKey("references.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("source_status", sa.String(32), nullable=False),
        sa.Column("combined_status", sa.String(128)),
        sa.Column(
            "selected_candidate_id",
            sa.Integer(),
            sa.ForeignKey("candidate_records.id", ondelete="SET NULL"),
        ),
        sa.Column("title_similarity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("author_similarity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("journal_similarity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("year_match", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("doi_match", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("differences", sa.JSON()),
        sa.Column("evidence", sa.JSON()),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_matches_run_ref", "match_results", ["run_id", "reference_id"])

    op.create_table(
        "search_cache",
        sa.Column("cache_key", sa.String(128), primary_key=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("payload", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("search_cache")
    op.drop_table("match_results")
    op.drop_table("candidate_records")
    op.drop_table("search_attempts")
    op.drop_table("run_references")
    op.drop_table("verification_runs")
    op.drop_table("references")
