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
DATABASE_URL = resolve_database_url(os.getenv("AVYRA_DATABASE_URL"), DEFAULT_DATABASE_URL)
API_TITLE = "Avyra API"
API_VERSION = "0.3.0"
API_V1_PREFIX = "/api/v1"
_default_origins = "http://127.0.0.1:5173,http://localhost:5173"
CORS_ORIGINS = [x.strip() for x in os.getenv("AVYRA_CORS_ORIGINS", _default_origins).split(",") if x.strip()]
ACADEMIC_PROFILES_DIR = Path(os.getenv("AVYRA_PROFILES_DIR", PROJECT_ROOT / "profiles")).expanduser().resolve()
