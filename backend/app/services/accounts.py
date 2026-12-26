"""Account operations. Route authorization is intentionally separate."""
from datetime import datetime, timedelta, timezone
import re
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.app.models.account import Account, AccountSession
from backend.app.services.closed_beta import email_allowed
from backend.app.services.account_security import hash_password, verify_password, new_session_token, session_token_hash


def create_account(db: Session, email: str, name: str, password: str) -> Account:
    email, name = email.strip().lower(), name.strip()
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Alamat email tidak valid.")
    if not 1 <= len(name) <= 80 or not 12 <= len(password) <= 256:
        raise ValueError("Isi nama dan gunakan kata sandi 12–256 karakter.")
    account = Account(email=email, display_name=name, password_hash=hash_password(password))
    db.add(account)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("Akun tidak dapat dibuat.") from exc
    return account


def authenticate(db: Session, email: str, password: str) -> Account | None:
    account = db.scalar(select(Account).where(Account.email == email.strip().lower()))
    if not account or not email_allowed(account.email) or not verify_password(password, account.password_hash):
        return None
    return account


def issue_session(db: Session, account: Account) -> str:
    token = new_session_token()
    db.add(AccountSession(token_hash=session_token_hash(token), account_id=account.id,
                          expires_at=datetime.now(timezone.utc) + timedelta(days=7)))
    db.commit()
    return token


def get_session_account(db: Session, token: str) -> Account | None:
    if len(token) > 128:
        return None
    row = db.get(AccountSession, session_token_hash(token))
    if not row:
        return None
    expiry = row.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= datetime.now(timezone.utc):
        return None
    account = db.get(Account, row.account_id)
    return account if account and email_allowed(account.email) else None


def revoke_session(db: Session, token: str) -> None:
    if len(token) > 128:
        return
    row = db.get(AccountSession, session_token_hash(token))
    if row:
        db.delete(row)
        db.commit()
