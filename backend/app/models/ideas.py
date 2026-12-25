from sqlalchemy import ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class IdeaRoom(Base):
    __tablename__ = "idea_rooms"
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("research_projects.id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[int] = mapped_column(default=1)
    profile: Mapped[dict] = mapped_column(JSON, default=dict)
    turns: Mapped[list] = mapped_column(JSON, default=list)
    accepted: Mapped[int | None] = mapped_column(nullable=True)

    __mapper_args__ = {"version_id_col": version}
