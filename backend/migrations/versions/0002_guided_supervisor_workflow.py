"""Add guided discovery and supervisor review loop. Revision ID: 0002_guided_workflow."""
from alembic import op
import sqlalchemy as sa

revision = "0002_guided_workflow"
down_revision = "0001_projects"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("research_projects", sa.Column("topic_brief", sa.Text(), nullable=True))
    op.create_table(
        "project_messages",
        sa.Column("id", sa.String(32), primary_key=True, nullable=False),
        sa.Column("project_id", sa.String(32), sa.ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("discovery_field", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_project_messages_project_created", "project_messages", ["project_id", "created_at"])
    op.create_table(
        "supervisor_reviews",
        sa.Column("id", sa.String(32), primary_key=True, nullable=False),
        sa.Column("project_id", sa.String(32), sa.ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("feedback_text", sa.Text(), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="recorded"),
        sa.Column("revision_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resubmitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("project_id", "round_number", name="uq_supervisor_review_round"),
    )
    op.create_index("ix_supervisor_reviews_project_created", "supervisor_reviews", ["project_id", "created_at"])

def downgrade() -> None:
    op.drop_index("ix_supervisor_reviews_project_created", table_name="supervisor_reviews")
    op.drop_table("supervisor_reviews")
    op.drop_index("ix_project_messages_project_created", table_name="project_messages")
    op.drop_table("project_messages")
    op.drop_column("research_projects", "topic_brief")
