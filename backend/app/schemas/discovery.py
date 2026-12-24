from __future__ import annotations
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class DiscoveryMessageCreate(BaseModel):
    use_ai: bool = False
    confirm_cloud_data_transfer: bool = False
    expected_field: str | None = None
    content: str = Field(min_length=1, max_length=4000)


class DiscoveryMessageRead(BaseModel):
    id: str
    role: str
    content: str
    discovery_field: str | None
    created_at: datetime


class DiscoveryState(BaseModel):
    project_id: str
    completed: bool
    current_field: str | None
    next_question: str | None
    messages: list[DiscoveryMessageRead]
    student_context: dict[str, Any]
