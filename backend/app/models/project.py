from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4
from sqlalchemy import DateTime, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.core.database import Base

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

class ResearchProject(Base):
    __tablename__ = "research_projects"
    __table_args__ = (
        Index("ix_research_projects_updated_at", "updated_at"),
        Index("ix_research_projects_status", "status"),
        Index("ix_research_projects_owner_id", "owner_id"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    owner_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="Riset Baru")
    academic_profile_id: Mapped[str] = mapped_column(String(120), nullable=False, default="fisika-elektronika-instrumentasi")
    current_stage: Mapped[str] = mapped_column(String(64), nullable=False, default="discovery")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    student_context: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    topic_brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
