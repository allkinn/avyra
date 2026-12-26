"""Persistent counters for closed-beta AI requests."""
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.core.database import Base


class BetaCounter(Base):
    __tablename__ = "beta_counters"
    key: Mapped[str] = mapped_column(String(160), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
