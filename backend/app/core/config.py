from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def resolve_database_url(configured_url: str | None, default_url: str) -> str:
    """Use the configured SQLAlchemy URL, or fall back when it is unset/blank."""
    value = (configured_url or "").strip()
    return value or default_url


DATA_DIR = Path(os.getenv("AVYRA_DATA_DIR", PROJECT_ROOT / "data")).expanduser().resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_DATABASE_PATH = DATA_DIR / "avyra.db"
DEFAULT_DATABASE_URL = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
_configured_database = os.getenv("AVYRA_DATABASE_URL")
if os.getenv("VERCEL") == "1":
    _configured_database = _configured_database or os.getenv("POSTGRES_URL")
    if not _configured_database:
        raise RuntimeError("Vercel deployment requires a persistent database URL")
    if not (os.getenv("AVYRA_MULTIUSER", "").lower() == "true" and
            os.getenv("AVYRA_CLOSED_BETA", "").lower() == "true"):
        raise RuntimeError("Vercel deployment requires closed beta multi-user mode")
    if _configured_database.startswith("postgres://"):
        _configured_database = "postgresql+psycopg://" + _configured_database[len("postgres://"):]
    elif _configured_database.startswith("postgresql://"):
        _configured_database = "postgresql+psycopg://" + _configured_database[len("postgresql://"):]
    if not _configured_database.startswith("postgresql+psycopg://"):
        raise RuntimeError("Vercel deployment requires PostgreSQL")
DATABASE_URL = resolve_database_url(_configured_database, DEFAULT_DATABASE_URL)
API_TITLE = "Avyra API"
API_VERSION = "0.3.0"
API_V1_PREFIX = "/api/v1"
_default_origins = "http://127.0.0.1:5173,http://localhost:5173"
CORS_ORIGINS = [x.strip() for x in os.getenv("AVYRA_CORS_ORIGINS", _default_origins).split(",") if x.strip()]
if os.getenv("VERCEL") == "1":
    for _name in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        _host = os.getenv(_name, "")
        if _host.endswith(".vercel.app") and "/" not in _host and ":" not in _host:
            CORS_ORIGINS.append("https://" + _host)
ACADEMIC_PROFILES_DIR = Path(os.getenv("AVYRA_PROFILES_DIR", PROJECT_ROOT / "profiles")).expanduser().resolve()
