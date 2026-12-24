from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.project import ResearchProject
from backend.app.models.supervisor_review import SupervisorReview
from backend.app.schemas.supervisor import (
    SubmitTopicForSupervisor,
    SupervisorResubmission,
    SupervisorReviewCreate,
)
from backend.app.services.supervisor import list_reviews

router = APIRouter(prefix="/projects/{project_id}", tags=["supervisor feedback loop"])


def require_project(db: Session, project_id: str) -> ResearchProject:
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project tidak ditemukan.")
    return project


@router.post("/submit-to-supervisor")
def submit_topic(
    project_id: str,
    payload: SubmitTopicForSupervisor,
    db: Session = Depends(get_db),
) -> dict:
    project = require_project(db, project_id)
    if project.current_stage not in {"topic_exploration", "topic_validation", "supervisor_revision"}:
        raise HTTPException(
            status_code=409,
            detail="Project belum berada pada tahap pengajuan topik kepada pembimbing.",
        )
    project.topic_brief = payload.topic_brief.strip()
    project.current_stage = "awaiting_supervisor"
    project.updated_at = datetime.now(timezone.utc)
    db.add(project)
    db.commit()
    db.refresh(project)
    return {
        "project_id": project.id,
        "current_stage": project.current_stage,
        "topic_brief": project.topic_brief,
    }


@router.get("/supervisor-reviews")
def get_reviews(project_id: str, db: Session = Depends(get_db)) -> list[dict]:
    require_project(db, project_id)
    return list_reviews(db, project_id)


@router.post("/supervisor-reviews", status_code=status.HTTP_201_CREATED)
def add_review(
    project_id: str,
    payload: SupervisorReviewCreate,
    db: Session = Depends(get_db),
) -> dict:
    project = require_project(db, project_id)
    if project.current_stage != "awaiting_supervisor":
        raise HTTPException(
            status_code=409,
            detail="Catatan pembimbing hanya dapat dicatat saat usulan menunggu pembimbing.",
        )
    last_round = db.scalar(
        select(func.max(SupervisorReview.round_number)).where(
            SupervisorReview.project_id == project_id
        )
    ) or 0
    review = SupervisorReview(
        project_id=project_id,
        round_number=last_round + 1,
        feedback_text=payload.feedback_text.strip(),
        decision=payload.decision,
        status=payload.decision,
    )
    project.current_stage = (
        "supervisor_revision"
        if payload.decision == "changes_requested"
        else "topic_approved"
    )
    project.updated_at = datetime.now(timezone.utc)
    db.add(review)
    db.add(project)
    db.commit()
    db.refresh(review)
    return {
        "id": review.id,
        "round_number": review.round_number,
        "feedback_text": review.feedback_text,
        "decision": review.decision,
        "status": review.status,
        "revision_summary": review.revision_summary,
        "created_at": review.created_at,
        "resubmitted_at": review.resubmitted_at,
    }


@router.post("/supervisor-reviews/{review_id}/resubmit")
def resubmit(
    project_id: str,
    review_id: str,
    payload: SupervisorResubmission,
    db: Session = Depends(get_db),
) -> dict:
    project = require_project(db, project_id)
    review = db.get(SupervisorReview, review_id)
    if review is None or review.project_id != project_id:
        raise HTTPException(status_code=404, detail="Putaran review tidak ditemukan.")
    if review.decision != "changes_requested" or review.status != "changes_requested":
        raise HTTPException(status_code=409, detail="Putaran ini tidak menunggu revisi.")
    review.revision_summary = payload.revision_summary.strip()
    review.status = "resubmitted"
    review.resubmitted_at = datetime.now(timezone.utc)
    project.current_stage = "awaiting_supervisor"
    project.updated_at = datetime.now(timezone.utc)
    db.add(review)
    db.add(project)
    db.commit()
    db.refresh(review)
    return {
        "id": review.id,
        "round_number": review.round_number,
        "feedback_text": review.feedback_text,
        "decision": review.decision,
        "status": review.status,
        "revision_summary": review.revision_summary,
        "created_at": review.created_at,
        "resubmitted_at": review.resubmitted_at,
        "current_stage": project.current_stage,
    }


@router.post("/start-proposal")
def start_proposal(project_id: str, db: Session = Depends(get_db)) -> dict:
    project = require_project(db, project_id)
    if project.current_stage != "topic_approved":
        raise HTTPException(
            status_code=409,
            detail="Proposal Bab I–III baru dapat dimulai setelah persetujuan topik pembimbing dicatat.",
        )
    project.current_stage = "proposal_drafting"
    project.updated_at = datetime.now(timezone.utc)
    db.add(project)
    db.commit()
    return {"project_id": project.id, "current_stage": project.current_stage}
