"""Deployment configuration must fail closed outside the local runtime."""
import os
import subprocess
import sys


def run_config(tmp_path, **overrides):
    env = os.environ.copy()
    for key in ("AVYRA_DATABASE_URL", "POSTGRES_URL", "AVYRA_MULTIUSER", "AVYRA_CLOSED_BETA"):
        env.pop(key, None)
    env.update(VERCEL="1", AVYRA_DATA_DIR=str(tmp_path), **overrides)
    return subprocess.run(
        [sys.executable, "-c", "from backend.app.core.config import DATABASE_URL; print(DATABASE_URL.split('://')[0])"],
        env=env, text=True, capture_output=True, check=False,
    )


def test_vercel_requires_persistent_database(tmp_path):
    result = run_config(tmp_path, AVYRA_MULTIUSER="true", AVYRA_CLOSED_BETA="true")
    assert result.returncode != 0
    assert "requires a persistent database" in result.stderr


def test_vercel_requires_closed_beta(tmp_path):
    result = run_config(tmp_path, POSTGRES_URL="postgresql://localhost/test")
    assert result.returncode != 0
    assert "requires closed beta" in result.stderr


def test_vercel_normalizes_neon_url(tmp_path):
    result = run_config(tmp_path, AVYRA_MULTIUSER="true", AVYRA_CLOSED_BETA="true",
                        POSTGRES_URL="postgresql://localhost/test")
    assert result.returncode == 0
    assert result.stdout.strip() == "postgresql+psycopg"
