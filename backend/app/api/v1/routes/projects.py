from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select, update
from backend.app.models.ai_gateway import AIUsageEvent
from backend.app.models.discussion import Discussion
from backend.app.models.ideas import IdeaRoom
from backend.app.models.conversation import ProjectMessage
from backend.app.models.proposal import ProposalWorkspace
from backend.app.models.supervisor_review import SupervisorReview
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.identity import current_owner
from backend.app.models.project import ResearchProject
from backend.app.schemas.project import ProjectCreate, ProjectRead, ProjectUpdate
from backend.app.services.academic_profiles import AcademicProfileNotFoundError, get_profile

router = APIRouter(prefix="/projects", tags=["research projects"])


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ResearchProject:
    try:
        get_profile(payload.academic_profile_id)
    except AcademicProfileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Academic profile yang dipilih tidak tersedia.",
        ) from exc

    project = ResearchProject(
        owner_id=None if current_owner.get()=="local" else current_owner.get(),
        title=payload.title,
        academic_profile_id=payload.academic_profile_id,
        current_stage="discovery",
        status="active",
        student_context=payload.student_context,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectRead])
def list_projects(
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ResearchProject]:
    statement = (
        select(ResearchProject)
        .where(ResearchProject.owner_id.is_(None) if current_owner.get()=="local" else ResearchProject.owner_id == current_owner.get())
        .order_by(ResearchProject.updated_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: str, db: Session = Depends(get_db)) -> ResearchProject:
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project tidak ditemukan."
        )
    return project


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ResearchProject:
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project tidak ditemukan."
        )

    changes = payload.model_dump(exclude_unset=True)
    if ("topic_brief" in changes and changes["topic_brief"] is not None
            and changes["topic_brief"] != project.topic_brief
            and project.current_stage not in {"discovery", "topic_exploration", "topic_validation"}):
        raise HTTPException(status_code=409, detail="Buka kembali topik sebelum mengubah usulan yang sudah diajukan.")
    for field, value in changes.items():
        if value is not None:
            setattr(project, field, value)
    project.updated_at = datetime.now(timezone.utc)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, db: Session = Depends(get_db)) -> None:
    project = get_project(project_id, db)
    # SQLite connections may have FK enforcement disabled. Mirror the schema
    # explicitly in one transaction, retaining anonymous usage accounting.
    for model in (ProjectMessage, SupervisorReview, ProposalWorkspace, Discussion, IdeaRoom):
        db.execute(delete(model).where(model.project_id == project_id))
    db.execute(
        update(AIUsageEvent).where(AIUsageEvent.project_id == project_id).values(project_id=None)
    )
    db.delete(project)
    db.commit()
