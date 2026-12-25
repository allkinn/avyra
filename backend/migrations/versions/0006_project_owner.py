"""Prepare ownership for multi-user projects without assigning existing data."""
from alembic import op
import sqlalchemy as sa

revision = "0006_project_owner"
down_revision = "0005_topic_discussions"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("research_projects", sa.Column("owner_id", sa.String(32), nullable=True))
    op.create_index("ix_research_projects_owner_id", "research_projects", ["owner_id"])


def downgrade():
    op.drop_index("ix_research_projects_owner_id", table_name="research_projects")
    op.drop_column("research_projects", "owner_id")
