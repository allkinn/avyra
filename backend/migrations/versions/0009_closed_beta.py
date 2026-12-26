"""Add durable closed-beta request counters."""
from alembic import op
import sqlalchemy as sa

revision = "0009_closed_beta"
down_revision = "0008_idea_rooms"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("beta_counters", sa.Column("key", sa.String(160), primary_key=True),
                    sa.Column("count", sa.Integer(), nullable=False))


def downgrade():
    op.drop_table("beta_counters")
