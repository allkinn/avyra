"""Account sessions for the optional multi-user mode."""
import os
import time
from threading import Lock
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.services import closed_beta
from backend.app.services.accounts import authenticate, create_account, issue_session, get_session_account, revoke_session

router = APIRouter(prefix="/account", tags=["account"])
COOKIE = "avyra_session"
_attempts: dict[str, list[float]] = {}
_lock = Lock()


def limit_attempts(request: Request):
    # Per-process safeguard. Public deployments still need a shared reverse-proxy limit.
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _lock:
        if len(_attempts) > 10000:
            _attempts.clear()
        recent = [item for item in _attempts.get(ip, []) if now - item < 60]
        if len(recent) >= 15:
            raise HTTPException(429, "Terlalu banyak percobaan. Coba lagi dalam satu menit.")
        _attempts[ip] = [*recent, now]


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)

class Register(Login):
    name: str = Field(max_length=80)
    invite_code: str | None = Field(default=None, max_length=128)


def expose(account):
    return {"id": account.id, "email": account.email, "name": account.display_name}


def set_session(response: Response, token: str):
    response.set_cookie(COOKIE, token, max_age=7*86400, httponly=True, samesite="lax", secure=os.getenv("AVYRA_COOKIE_SECURE", "true").lower() == "true", path="/")

@router.get("/beta-status")
def beta_status():
    return {"enabled": closed_beta.enabled() and not closed_beta.public_registration()}


@router.post("/register", status_code=201)
def register(payload: Register, request: Request, response: Response, db: Session = Depends(get_db)):
    limit_attempts(request)
    if not closed_beta.invite_valid(payload.email, payload.invite_code):
        raise HTTPException(403, "Pendaftaran beta memerlukan email dan kode undangan yang valid.")
    try:
        account = create_account(db, payload.email, payload.name, payload.password)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    set_session(response, issue_session(db, account))
    return expose(account)

@router.post("/login")
def login(payload: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    limit_attempts(request)
    account = authenticate(db, payload.email, payload.password)
    if not account:
        raise HTTPException(401, "Email atau kata sandi salah.")
    set_session(response, issue_session(db, account))
    return expose(account)

@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    account = get_session_account(db, request.cookies.get(COOKIE, ""))
    if not account:
        raise HTTPException(401, "Silakan masuk.")
    return expose(account)

@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    revoke_session(db, request.cookies.get(COOKIE, ""))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}
