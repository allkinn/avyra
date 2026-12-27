"""Invite-only beta admission and durable sponsored inference reservations."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.app.models.closed_beta import BetaCounter


def enabled() -> bool:
    return os.getenv("AVYRA_CLOSED_BETA", "false").lower() == "true"


def public_registration() -> bool:
    return enabled() and os.getenv("AVYRA_PUBLIC_BETA", "false").lower() == "true"


def invite_hashes() -> dict[str, str]:
    # Invalid configuration fails closed; never expose email addresses or hashes.
    try:
        raw = json.loads(os.getenv("AVYRA_BETA_INVITES", "{}"))
        if not isinstance(raw, dict) or len(raw) > 5:
            return {}
        normalized = {str(email).strip().lower(): digest for email, digest in raw.items()}
        if len(normalized) != len(raw) or any(
            not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            for email, digest in normalized.items()
        ):
            return {}
        return normalized
    except (ValueError, TypeError):
        return {}


def email_allowed(email: str) -> bool:
    return not enabled() or public_registration() or email.strip().lower() in invite_hashes()


def invite_valid(email: str, code: str | None) -> bool:
    if not enabled() or public_registration():
        return True
    expected = invite_hashes().get(email.strip().lower(), "")
    supplied = hashlib.sha256((code or "").strip().encode("utf-8")).hexdigest()
    return bool(expected) and hmac.compare_digest(expected, supplied)


def sponsored_model() -> str:
    if not enabled() or not os.getenv("AVYRA_BETA_API_KEY", "").strip():
        return ""
    model = os.getenv("AVYRA_BETA_GEMINI_MODEL", "").strip()
    return model if re.fullmatch(r"gemini-[a-zA-Z0-9.\-]+", model) else ""


def limit(name: str, default: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        return 0
    return min(maximum, max(0, value))


def usage_limits() -> tuple[int, int, int, int]:
    return (
        limit("AVYRA_BETA_DAILY_REQUEST_LIMIT", 5, 100),
        limit("AVYRA_BETA_TOTAL_REQUEST_LIMIT", 100, 2000),
        limit("AVYRA_BETA_MAX_INPUT_BYTES", 60000, 120000),
        limit("AVYRA_BETA_MAX_OUTPUT_TOKENS", 6000, 12000),
    )


def counter_keys(owner: str) -> tuple[str, str]:
    day = datetime.now(timezone.utc).date().isoformat()
    return ("global:total", f"user:{owner}:{day}")


def remaining(db: Session, owner: str) -> dict:
    daily, total, max_input, max_output = usage_limits()
    global_key, user_key = counter_keys(owner)
    global_row, user_row = db.get(BetaCounter, global_key), db.get(BetaCounter, user_key)
    return {
        "enabled": enabled(),
        "sponsored_model": sponsored_model() or None,
        "daily_remaining": max(0, daily - (user_row.count if user_row else 0)),
        "total_remaining": max(0, total - (global_row.count if global_row else 0)),
        "daily_limit": daily,
        "max_input_bytes": max_input,
        "max_output_tokens": max_output,
    }


def reserve(db: Session, owner: str, input_bytes: int, output_tokens: int) -> None:
    """Atomically reserve one attempt before calling the provider.

    Global first, then daily account counter. Failed provider attempts still count.
    Do not release a reservation when billing may already have occurred.
    """
    daily, total, max_input, max_output = usage_limits()
    if not sponsored_model() or owner == "local":
        raise HTTPException(403, "AI sponsor beta tidak tersedia.")
    if input_bytes > max_input or output_tokens > max_output:
        raise HTTPException(422, "Permintaan terlalu besar untuk kuota AI beta. Persingkat konteks.")
    dialect = db.get_bind().dialect.name
    insert = {"sqlite": sqlite_insert, "postgresql": postgres_insert}.get(dialect)
    if insert is None:
        raise HTTPException(503, "Database belum mendukung penghitung kuota beta.")
    global_key, user_key = counter_keys(owner)
    try:
        for key, cap in ((global_key, total), (user_key, daily)):
            db.execute(insert(BetaCounter).values(key=key, count=0).on_conflict_do_nothing(index_elements=["key"]))
            result = db.execute(update(BetaCounter).where(
                BetaCounter.key == key, BetaCounter.count < cap,
            ).values(count=BetaCounter.count + 1))
            if result.rowcount != 1:
                raise HTTPException(429, "Kuota AI beta habis. Gunakan fitur non-AI atau API key pribadi.")
        db.commit()
    except Exception:
        db.rollback()
        raise
