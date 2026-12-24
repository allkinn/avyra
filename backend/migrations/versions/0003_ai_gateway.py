"""Create AI Gateway tables. Revision ID: 0003_ai_gateway."""
from alembic import op
import sqlalchemy as sa

revision = "0003_ai_gateway"
down_revision = "0002_guided_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_provider_connections",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner_id", sa.String(120), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("connection_type", sa.String(16), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("base_url", sa.String(500)),
        sa.Column("encrypted_secret", sa.Text()),
        sa.Column("encryption_key_version", sa.String(16)),
        sa.Column("connection_status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("last_tested_at", sa.DateTime(timezone=True)),
        sa.Column("last_test_message", sa.String(240)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_connections_owner_provider", "ai_provider_connections", ["owner_id", "provider"])

    op.create_table(
        "ai_model_catalog",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("model_id", sa.String(180), nullable=False),
        sa.Column("display_name", sa.String(180), nullable=False),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("context_window", sa.Integer()),
        sa.Column("max_output_tokens", sa.Integer()),
        sa.Column("input_price_per_million", sa.Float()),
        sa.Column("output_price_per_million", sa.Float()),
        sa.Column("pricing_version", sa.String(80)),
        sa.Column("availability_status", sa.String(24), nullable=False, server_default="discovered"),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider", "model_id", name="uq_ai_model_provider_id"),
    )
    op.create_index("ix_ai_models_provider_availability", "ai_model_catalog", ["provider", "availability_status"])

    op.create_table(
        "ai_preferences",
        sa.Column("owner_id", sa.String(120), primary_key=True),
        sa.Column("mode", sa.String(16), nullable=False, server_default="simple"),
        sa.Column("performance_mode", sa.String(16), nullable=False, server_default="auto"),
        sa.Column("default_connection_id", sa.String(32), sa.ForeignKey("ai_provider_connections.id", ondelete="SET NULL")),
        sa.Column("default_model_id", sa.String(180)),
        sa.Column("cloud_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ask_before_cloud", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("local_preferred", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("daily_budget_limit", sa.Float()),
        sa.Column("monthly_budget_limit", sa.Float()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "ai_agent_assignments",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner_id", sa.String(120), nullable=False),
        sa.Column("agent_key", sa.String(80), nullable=False),
        sa.Column("selection_strategy", sa.String(16), nullable=False, server_default="inherit"),
        sa.Column("provider_connection_id", sa.String(32), sa.ForeignKey("ai_provider_connections.id", ondelete="SET NULL")),
        sa.Column("model_id", sa.String(180)),
        sa.Column("quality_profile", sa.String(16), nullable=False, server_default="balanced"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "agent_key", name="uq_ai_assignment_owner_agent"),
    )

    op.create_table(
        "ai_usage_events",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner_id", sa.String(120), nullable=False),
        sa.Column("project_id", sa.String(32), sa.ForeignKey("research_projects.id", ondelete="SET NULL")),
        sa.Column("agent_key", sa.String(80), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("model_id", sa.String(180), nullable=False),
        sa.Column("credential_source", sa.String(16), nullable=False),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("estimated_cost", sa.Float()),
        sa.Column("pricing_version", sa.String(80)),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_usage_owner_created", "ai_usage_events", ["owner_id", "created_at"])
    op.create_index("ix_ai_usage_project_agent", "ai_usage_events", ["project_id", "agent_key"])


def downgrade() -> None:
    op.drop_index("ix_ai_usage_project_agent", table_name="ai_usage_events")
    op.drop_index("ix_ai_usage_owner_created", table_name="ai_usage_events")
    op.drop_table("ai_usage_events")
    op.drop_table("ai_agent_assignments")
    op.drop_table("ai_preferences")
    op.drop_index("ix_ai_models_provider_availability", table_name="ai_model_catalog")
    op.drop_table("ai_model_catalog")
    op.drop_index("ix_ai_connections_owner_provider", table_name="ai_provider_connections")
    op.drop_table("ai_provider_connections")
