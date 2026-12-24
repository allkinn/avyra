from __future__ import annotations
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.core.database import Base

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

class AIProviderConnection(Base):
    __tablename__ = "ai_provider_connections"
    __table_args__ = (Index("ix_ai_connections_owner_provider", "owner_id", "provider"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    owner_id: Mapped[str] = mapped_column(String(120), nullable=False, default="local")
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    connection_type: Mapped[str] = mapped_column(String(16), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    encrypted_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    encryption_key_version: Mapped[str | None] = mapped_column(String(16), nullable=True)
    connection_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_message: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

class AIModelCatalog(Base):
    __tablename__ = "ai_model_catalog"
    __table_args__ = (UniqueConstraint("provider", "model_id", name="uq_ai_model_provider_id"), Index("ix_ai_models_provider_availability", "provider", "availability_status"))
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model_id: Mapped[str] = mapped_column(String(180), nullable=False)
    display_name: Mapped[str] = mapped_column(String(180), nullable=False)
    capabilities: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    context_window: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    input_price_per_million: Mapped[float | None] = mapped_column(Float, nullable=True)
    output_price_per_million: Mapped[float | None] = mapped_column(Float, nullable=True)
    pricing_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    availability_status: Mapped[str] = mapped_column(String(24), nullable=False, default="discovered")
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

class AIPreference(Base):
    __tablename__ = "ai_preferences"
    owner_id: Mapped[str] = mapped_column(String(120), primary_key=True, default="local")
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="simple")
    performance_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="auto")
    default_connection_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("ai_provider_connections.id", ondelete="SET NULL"), nullable=True)
    default_model_id: Mapped[str | None] = mapped_column(String(180), nullable=True)
    cloud_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ask_before_cloud: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    local_preferred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    daily_budget_limit: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_budget_limit: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

class AIAgentAssignment(Base):
    __tablename__ = "ai_agent_assignments"
    __table_args__ = (UniqueConstraint("owner_id", "agent_key", name="uq_ai_assignment_owner_agent"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    owner_id: Mapped[str] = mapped_column(String(120), nullable=False, default="local")
    agent_key: Mapped[str] = mapped_column(String(80), nullable=False)
    selection_strategy: Mapped[str] = mapped_column(String(16), nullable=False, default="inherit")
    provider_connection_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("ai_provider_connections.id", ondelete="SET NULL"), nullable=True)
    model_id: Mapped[str | None] = mapped_column(String(180), nullable=True)
    quality_profile: Mapped[str] = mapped_column(String(16), nullable=False, default="balanced")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

class AIUsageEvent(Base):
    __tablename__ = "ai_usage_events"
    __table_args__ = (Index("ix_ai_usage_owner_created", "owner_id", "created_at"), Index("ix_ai_usage_project_agent", "project_id", "agent_key"))
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    owner_id: Mapped[str] = mapped_column(String(120), nullable=False, default="local")
    project_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True)
    agent_key: Mapped[str] = mapped_column(String(80), nullable=False, default="manual")
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model_id: Mapped[str] = mapped_column(String(180), nullable=False)
    credential_source: Mapped[str] = mapped_column(String(16), nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    pricing_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
