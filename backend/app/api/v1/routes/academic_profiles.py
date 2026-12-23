from fastapi import APIRouter, HTTPException, status

from backend.app.schemas.academic_profile import AcademicProfileSummary
from backend.app.services.academic_profiles import (
    AcademicProfileNotFoundError,
    get_profile,
    list_profiles,
    summarize_profile,
)

router = APIRouter(prefix="/academic-profiles", tags=["academic profiles"])


@router.get("", response_model=list[AcademicProfileSummary])
def read_academic_profiles() -> list[dict]:
    return [summarize_profile(profile) for profile in list_profiles()]


@router.get("/{profile_id}")
def read_academic_profile(profile_id: str) -> dict:
    try:
        return get_profile(profile_id)
    except AcademicProfileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic profile tidak ditemukan.",
        ) from exc
