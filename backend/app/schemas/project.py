from __future__ import annotations
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator

class ProjectCreate(BaseModel):
    title: str = Field(default="Riset Baru", min_length=1, max_length=160)
    academic_profile_id: str = Field(default="fisika-elektronika-instrumentasi", min_length=3, max_length=120)
    student_context: dict[str, Any] = Field(default_factory=dict)
    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Judul project tidak boleh kosong.")
        return value

class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    topic_brief: str | None = Field(default=None, max_length=8000)
    student_context: dict[str, Any] | None = None
    @field_validator("title")
    @classmethod
    def clean_optional_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Judul project tidak boleh kosong.")
        return value

class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    academic_profile_id: str
    current_stage: str
    status: str
    description: str | None
    topic_brief: str | None
    student_context: dict[str, Any]
    created_at: datetime
    updated_at: datetime
