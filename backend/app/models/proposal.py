from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.core.database import Base
from backend.app.models.project import utc_now


class ProposalWorkspace(Base):
    __tablename__ = "proposal_workspaces"
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("research_projects.id", ondelete="CASCADE"), primary_key=True)
    sources: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    selected_dois: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    sections: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    review: Mapped[str] = mapped_column(String(16000), nullable=False, default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
