"""Store per-project idea exploration and accepted evidence."""
from alembic import op
import sqlalchemy as sa

revision = "0008_idea_rooms"
down_revision = "0007_accounts"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "idea_rooms",
        sa.Column("project_id", sa.String(32), sa.ForeignKey("research_projects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("turns", sa.JSON(), nullable=False),
        sa.Column("profile", sa.JSON(), nullable=False),
        sa.Column("accepted", sa.Integer(), nullable=True),
    )


def downgrade():
    op.drop_table("idea_rooms")
