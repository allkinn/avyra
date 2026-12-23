"""Create the local research-project table.

Revision ID: 0001_projects
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_projects"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_projects",
        sa.Column("id", sa.String(length=32), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column(
            "academic_profile_id",
            sa.String(length=120),
            nullable=False,
            server_default="fisika-elektronika-instrumentasi",
        ),
        sa.Column("current_stage", sa.String(length=64), nullable=False, server_default="discovery"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("student_context", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index("ix_research_projects_updated_at", "research_projects", ["updated_at"])
    op.create_index("ix_research_projects_status", "research_projects", ["status"])


def downgrade() -> None:
    op.drop_index("ix_research_projects_status", table_name="research_projects")
    op.drop_index("ix_research_projects_updated_at", table_name="research_projects")
    op.drop_table("research_projects")
