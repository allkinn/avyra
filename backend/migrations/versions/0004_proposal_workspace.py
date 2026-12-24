"""Persist proposal drafts and selected literature."""
from alembic import op
import sqlalchemy as sa

revision = "0004_proposal_workspace"
down_revision = "0003_ai_gateway"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "proposal_workspaces",
        sa.Column("project_id", sa.String(32), sa.ForeignKey("research_projects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("sources", sa.JSON(), nullable=False),
        sa.Column("selected_dois", sa.JSON(), nullable=False),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("review", sa.String(16000), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("proposal_workspaces")
