import os
import re
from starlette.responses import JSONResponse
from backend.app.core.identity import current_owner
from backend.app.services import closed_beta
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1.router import api_router
from backend.app.core.config import API_TITLE, API_V1_PREFIX, API_VERSION, CORS_ORIGINS

app = FastAPI(
    title=API_TITLE,
    version=API_VERSION,
    description="Local-first research workspace and AI Gateway API for Avyra.",
    docs_url="/docs",
    redoc_url="/redoc",
)



app.include_router(api_router, prefix=API_V1_PREFIX)


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {
        "name": "Avyra",
        "service": "api",
        "docs": "/docs",
        "health": f"{API_V1_PREFIX}/health",
    }


@app.middleware("http")
async def multiuser_guard(request, call_next):
    if os.getenv("AVYRA_MULTIUSER", "false").lower() != "true":
        if closed_beta.enabled():
            return JSONResponse({"detail": "Mode beta memerlukan AVYRA_MULTIUSER=true."}, status_code=503)
        return await call_next(request)
    path = request.url.path
    if request.method == "OPTIONS":
        return await call_next(request)
    # Reject browser cross-origin writes outside explicitly configured origins.
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in CORS_ORIGINS:
        return JSONResponse({"detail": "Origin tidak diizinkan."}, status_code=403)
    if path.startswith(f"{API_V1_PREFIX}/account/") or path in (f"{API_V1_PREFIX}/health", "/"):
        return await call_next(request)
    from backend.app.core.database import SessionLocal
    from backend.app.models.project import ResearchProject
    from backend.app.services.accounts import get_session_account
    with SessionLocal() as db:
        account = get_session_account(db, request.cookies.get("avyra_session", ""))
        if not account:
            return JSONResponse({"detail": "Silakan masuk."}, status_code=401)
        owner = account.id
        match = re.match(r"^" + re.escape(API_V1_PREFIX) + r"/projects/([^/]+)(?:/|$)", path)
        if match:
            project = db.get(ResearchProject, match.group(1))
            if not project or project.owner_id != owner:
                return JSONResponse({"detail": "Project tidak ditemukan."}, status_code=404)
    # Existing ChatGPT account authorization is tied to a machine-local profile.
    if path.startswith(f"{API_V1_PREFIX}/ai/chatgpt/"):
        return JSONResponse({"detail": "Integrasi akun ChatGPT belum tersedia untuk multi-pengguna."}, status_code=503)
    identity = current_owner.set(owner)
    try:
        return await call_next(request)
    finally:
        current_owner.reset(identity)


# CORS must wrap authentication errors as well as successful responses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)
