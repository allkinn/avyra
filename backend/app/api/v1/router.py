from fastapi import APIRouter
from backend.app.api.v1.routes import accounts, academic_profiles, ai, discovery, discussion, health, ideas, literature, projects, proposal, supervisor

api_router = APIRouter()
api_router.include_router(accounts.router)
api_router.include_router(health.router)
api_router.include_router(academic_profiles.router)
api_router.include_router(projects.router)
api_router.include_router(discovery.router)
api_router.include_router(discussion.router)
api_router.include_router(ideas.router)
api_router.include_router(literature.router)
api_router.include_router(supervisor.router)
api_router.include_router(proposal.router)
api_router.include_router(ai.router)
