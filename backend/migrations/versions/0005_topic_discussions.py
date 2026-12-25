"""Store per-project topic conversations and confirmed directions."""
from alembic import op
import sqlalchemy as sa

revision = "0005_topic_discussions"
down_revision = "0004_proposal_workspace"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "topic_discussions",
        sa.Column("project_id", sa.String(32), sa.ForeignKey("research_projects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("turns", sa.JSON(), nullable=False),
        sa.Column("profile", sa.JSON(), nullable=False),
        sa.Column("plan", sa.JSON(), nullable=False),
        sa.Column("approvals", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("topic_discussions")
