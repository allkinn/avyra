from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1.router import api_router
from backend.app.core.config import API_TITLE, API_V1_PREFIX, CORS_ORIGINS, API_VERSION

app = FastAPI(
    title=API_TITLE,
    version=API_VERSION,
    description="Local-first research workspace and academic workflow API for AVYRA.",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)

app.include_router(api_router, prefix=API_V1_PREFIX)


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {
        "name": "AVYRA",
        "service": "api",
        "docs": "/docs",
        "health": f"{API_V1_PREFIX}/health",
    }
