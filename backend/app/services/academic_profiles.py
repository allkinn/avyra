from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.app.core.config import ACADEMIC_PROFILES_DIR


class AcademicProfileNotFoundError(Exception):
    pass


def _read_profile(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Profil akademik tidak dapat dibaca: {path.name}") from exc
    if not isinstance(payload, dict) or not payload.get("profile_id"):
        raise RuntimeError(f"Format profil akademik tidak valid: {path.name}")
    return payload


def list_profiles() -> list[dict[str, Any]]:
    if not ACADEMIC_PROFILES_DIR.exists():
        return []
    profiles = [_read_profile(path) for path in sorted(ACADEMIC_PROFILES_DIR.glob("*.json"))]
    profiles.sort(key=lambda item: item.get("display_name", "").casefold())
    return profiles


def get_profile(profile_id: str) -> dict[str, Any]:
    for profile in list_profiles():
        if profile.get("profile_id") == profile_id:
            return profile
    raise AcademicProfileNotFoundError(profile_id)


def summarize_profile(profile: dict[str, Any]) -> dict[str, Any]:
    institution = profile.get("institution") or {}
    faculty = profile.get("faculty") or {}
    return {
        "profile_id": profile["profile_id"],
        "display_name": profile.get("display_name", profile["profile_id"]),
        "profile_version": profile.get("profile_version", "unknown"),
        "profile_status": profile.get("profile_status", "unknown"),
        "institution": institution.get("name"),
        "faculty": faculty.get("name"),
        "formal_program_name": profile.get("formal_program_name"),
        "profile_scope": profile.get("profile_scope"),
    }
