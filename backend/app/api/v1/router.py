from fastapi import APIRouter

from backend.app.api.v1.routes import academic_profiles, health, projects

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(academic_profiles.router)
api_router.include_router(projects.router)
