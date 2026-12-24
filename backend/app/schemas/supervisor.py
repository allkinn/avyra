from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SubmitTopicForSupervisor(BaseModel):
    topic_brief: str = Field(min_length=20, max_length=8000)


class TopicCheck(BaseModel):
    topic_brief: str = Field(min_length=20, max_length=8000)
    confirm_cloud_data_transfer: bool = False


class SupervisorReviewCreate(BaseModel):
    feedback_text: str = Field(min_length=3, max_length=8000)
    decision: Literal["changes_requested", "approved"]


class SupervisorResubmission(BaseModel):
    revision_summary: str = Field(min_length=3, max_length=8000)
