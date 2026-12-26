from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.ai.credentials import CredentialResolverError, resolve_api_key
from backend.app.ai.crypto import CredentialEncryptionError, encrypt_secret
from backend.app.ai.domain import AIMessage, GenerationRequest, ProviderError
from backend.app.ai.gateway import (
    AGENT_KEYS,
    AIRoutingError,
    generate as gateway_generate,
    get_or_create_preferences,
    refresh_model_catalog,
    resolve_target,
)
from backend.app.ai.providers import (
    DEFAULT_BASE_URLS,
    PROVIDER_LABELS,
    get_adapter,
    managed_key_configured,
    validate_local_ollama_url,
)
from backend.app.core.database import get_db
from backend.app.core.identity import current_owner
from backend.app.services import closed_beta
from backend.app.models.ai_gateway import (
    AIAgentAssignment,
    AIModelCatalog,
    AIPreference,
    AIProviderConnection,
    AIUsageEvent,
)
from backend.app.models.project import ResearchProject

router = APIRouter(prefix="/ai", tags=["AI Gateway"])
CLOUD_PROVIDERS = {"openai", "anthropic", "gemini", "deepseek"}

def owner_id():
    return current_owner.get()


class ConnectionCreate(BaseModel):
    provider: str = Field(pattern="^(openai|anthropic|gemini|deepseek|ollama)$")
    connection_type: str = Field(pattern="^(managed|byok|local)$")
    label: str | None = Field(default=None, max_length=120)
    api_key: str | None = Field(default=None, min_length=8, max_length=4096)
    base_url: str | None = Field(default=None, max_length=500)

    @field_validator("label")
    @classmethod
    def clean_label(cls, value: str | None) -> str | None:
        return value.strip() if value else None


class ConnectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    owner_id: str
    provider: str
    connection_type: str
    label: str
    base_url: str | None
    connection_status: str
    last_tested_at: datetime | None
    last_test_message: str | None
    created_at: datetime
    updated_at: datetime


class ChatGPTStart(BaseModel):
    connection_id: str | None = Field(default=None, max_length=32)


@router.post("/chatgpt/start")
def start_chatgpt_signin(payload: ChatGPTStart, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    from backend.app.ai import chatgpt_signin
    try:
        chatgpt_signin.require_local(request)
        if payload.connection_id:
            row = db.get(AIProviderConnection, payload.connection_id)
            if row is None or row.owner_id != owner_id() or row.provider != "chatgpt":
                raise HTTPException(status_code=404, detail="Koneksi ChatGPT tidak ditemukan.")
        response.headers["Cache-Control"] = "no-store"
        return chatgpt_signin.start(payload.connection_id)
    except ProviderError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/chatgpt/attempts/{attempt_id}")
def get_chatgpt_attempt(attempt_id: str, request: Request, response: Response) -> dict:
    from backend.app.ai import chatgpt_signin
    try:
        chatgpt_signin.require_local(request)
        result = chatgpt_signin.status(attempt_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Proses login tidak ditemukan.")
        response.headers["Cache-Control"] = "no-store"
        return result
    except ProviderError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.delete("/chatgpt/attempts/{attempt_id}")
def cancel_chatgpt_attempt(attempt_id: str, request: Request) -> dict:
    from backend.app.ai import chatgpt_signin
    try:
        chatgpt_signin.require_local(request)
        return {"cancelled": chatgpt_signin.cancel(attempt_id)}
    except ProviderError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/chatgpt/connections/{connection_id}/signout")
def signout_chatgpt(connection_id: str, request: Request, db: Session = Depends(get_db)) -> dict:
    from backend.app.ai import chatgpt_plan, chatgpt_signin
    try:
        chatgpt_signin.require_local(request)
        row = db.get(AIProviderConnection, connection_id)
        if row is None or row.owner_id != owner_id() or row.provider != "chatgpt":
            raise HTTPException(status_code=404, detail="Koneksi ChatGPT tidak ditemukan.")
        chatgpt_signin.begin_account_removal(connection_id)
        try:
            revoked = chatgpt_plan.sign_out(connection_id)
            row.connection_status = "signed_out"
            row.last_test_message = "Akun keluar. Hubungkan kembali untuk memakai paket ChatGPT."
            preferences = db.get(AIPreference, owner_id())
            if preferences and preferences.default_connection_id == connection_id:
                preferences.default_connection_id = None
                preferences.default_model_id = None
            assignments = db.scalars(select(AIAgentAssignment).where(
                AIAgentAssignment.owner_id == owner_id(),
                AIAgentAssignment.provider_connection_id == connection_id,
            )).all()
            for assignment in assignments:
                assignment.selection_strategy = "inherit"
                assignment.provider_connection_id = None
                assignment.model_id = None
            db.commit()
            return {"revoked": revoked}
        finally:
            chatgpt_signin.end_account_removal(connection_id)
    except ProviderError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


class PreferencesPatch(BaseModel):
    mode: str | None = Field(default=None, pattern="^(simple|advanced)$")
    performance_mode: str | None = Field(default=None, pattern="^(auto|fast|balanced|quality|local)$")
    default_connection_id: str | None = None
    default_model_id: str | None = Field(default=None, max_length=180)
    cloud_allowed: bool | None = None
    ask_before_cloud: bool | None = None
    local_preferred: bool | None = None
    daily_budget_limit: float | None = Field(default=None, ge=0)
    monthly_budget_limit: float | None = Field(default=None, ge=0)


class PreferencesRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    owner_id: str
    mode: str
    performance_mode: str
    default_connection_id: str | None
    default_model_id: str | None
    cloud_allowed: bool
    ask_before_cloud: bool
    local_preferred: bool
    daily_budget_limit: float | None
    monthly_budget_limit: float | None
    updated_at: datetime


class AssignmentWrite(BaseModel):
    selection_strategy: str = Field(pattern="^(inherit|pinned)$")
    provider_connection_id: str | None = None
    model_id: str | None = Field(default=None, max_length=180)
    quality_profile: str = Field(default="balanced", pattern="^(fast|balanced|quality)$")


class AssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    owner_id: str
    agent_key: str
    selection_strategy: str
    provider_connection_id: str | None
    model_id: str | None
    quality_profile: str
    updated_at: datetime


class GenerateMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=40000)


class GenerateRequest(BaseModel):
    agent_key: str = Field(default="manual", max_length=80)
    project_id: str | None = None
    connection_id: str | None = None
    model_id: str | None = Field(default=None, max_length=180)
    system_instruction: str | None = Field(default=None, max_length=12000)
    messages: list[GenerateMessage] = Field(min_length=1, max_length=80)
    max_output_tokens: int = Field(default=2048, ge=1, le=32768)
    temperature: float | None = Field(default=None, ge=0, le=2)
    confirm_cloud_data_transfer: bool = False


class GenerateResponse(BaseModel):
    content: str
    provider: str
    model_id: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    estimated_cost: float | None
    credential_source: str
    request_id: str


def _connection_read(row: AIProviderConnection) -> dict:
    # Deliberately excludes encrypted_secret and all plaintext credentials.
    return {
        "id": row.id,
        "owner_id": row.owner_id,
        "provider": row.provider,
        "connection_type": row.connection_type,
        "label": row.label,
        "base_url": row.base_url,
        "connection_status": row.connection_status,
        "last_tested_at": row.last_tested_at,
        "last_test_message": row.last_test_message,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


@router.get("/providers")
def list_providers() -> list[dict]:
    return [
        {
            "provider": provider,
            "display_name": label,
            "supports_byok": provider in CLOUD_PROVIDERS,
            "managed_available": owner_id() == "local" and managed_key_configured(provider),
            "supports_local": provider == "ollama",
            "default_base_url": DEFAULT_BASE_URLS[provider],
        }
        for provider, label in PROVIDER_LABELS.items()
    ]


@router.get("/connections", response_model=list[ConnectionRead])
def list_connections(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(
        select(AIProviderConnection)
        .where(AIProviderConnection.owner_id == owner_id())
        .order_by(AIProviderConnection.created_at.desc())
    ).all()
    return [_connection_read(row) for row in rows]


@router.post("/connections", response_model=ConnectionRead, status_code=status.HTTP_201_CREATED)
def create_connection(payload: ConnectionCreate, db: Session = Depends(get_db)) -> dict:
    provider = payload.provider
    source = payload.connection_type
    encrypted_secret = None
    key_version = None
    base_url = None

    if owner_id() != "local" and source in {"managed", "local"}:
        raise HTTPException(403, "Koneksi ini belum tersedia dalam mode multi-pengguna. Gunakan API key pribadi.")
    if source == "managed":
        if provider not in CLOUD_PROVIDERS or payload.api_key or payload.base_url:
            raise HTTPException(
                status_code=422,
                detail="Koneksi managed hanya berlaku untuk provider cloud dan menggunakan key operator.",
            )
        if not managed_key_configured(provider):
            raise HTTPException(
                status_code=409,
                detail=f"API key managed {provider} belum dikonfigurasi di backend .env.",
            )
    elif source == "byok":
        if provider not in CLOUD_PROVIDERS or not payload.api_key:
            raise HTTPException(status_code=422, detail="BYOK memerlukan API key untuk provider cloud.")
        if payload.base_url:
            raise HTTPException(status_code=422, detail="Custom endpoint cloud belum diizinkan pada MVP.")
        try:
            encrypted_secret, key_version = encrypt_secret(payload.api_key)
        except CredentialEncryptionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    elif source == "local":
        if provider != "ollama" or payload.api_key:
            raise HTTPException(
                status_code=422,
                detail="Koneksi local saat ini hanya mendukung Ollama tanpa API key.",
            )
        try:
            base_url = validate_local_ollama_url(payload.base_url)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    row = AIProviderConnection(
        owner_id=owner_id(),
        provider=provider,
        connection_type=source,
        label=payload.label or f"{PROVIDER_LABELS[provider]} · {source.upper()}",
        base_url=base_url,
        encrypted_secret=encrypted_secret,
        encryption_key_version=key_version,
        connection_status="pending",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _connection_read(row)


@router.post("/connections/{connection_id}/test")
def test_connection(connection_id: str, db: Session = Depends(get_db)) -> dict:
    row = db.get(AIProviderConnection, connection_id)
    if row is None or row.owner_id != owner_id():
        raise HTTPException(status_code=404, detail="Koneksi AI tidak ditemukan.")
    is_chatgpt = row.provider == "chatgpt" and row.connection_type == "chatgpt"
    try:
        if is_chatgpt:
            from backend.app.ai.chatgpt_plan import list_models as list_chatgpt_models
            models = list_chatgpt_models(row.id)
        else:
            key = resolve_api_key(row)
            models = get_adapter(row.provider).list_models(key, row.base_url)
            if not models and row.provider in CLOUD_PROVIDERS:
                raise ProviderError("Koneksi berhasil, tetapi tidak ada model teks yang tersedia untuk API key ini. Periksa akses model dan billing provider.")
        saved = refresh_model_catalog(db, row, models)
        message = f"Koneksi berhasil. {len(models)} model terdeteksi."
        if is_chatgpt:
            result = db.execute(update(AIProviderConnection).where(
                AIProviderConnection.id == connection_id,
                AIProviderConnection.connection_status != "signed_out",
            ).values(connection_status="connected", last_test_message=message, last_tested_at=datetime.now(timezone.utc)))
            if result.rowcount != 1:
                db.rollback()
                raise HTTPException(status_code=409, detail="Akun ChatGPT telah keluar. Hubungkan kembali.")
        else:
            row.connection_status = "connected"
            row.last_test_message = message
            row.last_tested_at = datetime.now(timezone.utc)
            db.add(row)
        db.commit()
        db.refresh(row)
        return {
            "connection": _connection_read(row),
            "models": [
                {
                    "provider": model.provider,
                    "model_id": model.model_id,
                    "display_name": model.display_name,
                    "capabilities": model.capabilities,
                    "context_window": model.context_window,
                    "max_output_tokens": model.max_output_tokens,
                }
                for model in saved
            ],
        }
    except (CredentialResolverError, ProviderError) as exc:
        if not is_chatgpt:
            row.connection_status = "error"
            row.last_test_message = str(exc)[:240]
            row.last_tested_at = datetime.now(timezone.utc)
            db.add(row)
            db.commit()
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_connection(connection_id: str, db: Session = Depends(get_db)) -> None:
    row = db.get(AIProviderConnection, connection_id)
    if row is None or row.owner_id != owner_id():
        raise HTTPException(status_code=404, detail="Koneksi AI tidak ditemukan.")
    is_chatgpt = row.provider == "chatgpt"
    if is_chatgpt:
        if row.connection_status != "signed_out":
            raise HTTPException(status_code=409, detail="Keluar dari akun ChatGPT sebelum menghapus koneksi.")
        from backend.app.ai import chatgpt_signin
        try:
            chatgpt_signin.begin_account_removal(connection_id)
        except ProviderError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    try:
        prefs = get_or_create_preferences(db, owner_id())
        if prefs.default_connection_id == connection_id:
            prefs.default_connection_id = None
            prefs.default_model_id = None
        assignments = db.scalars(
            select(AIAgentAssignment).where(
                AIAgentAssignment.owner_id == owner_id(),
                AIAgentAssignment.provider_connection_id == connection_id,
            )
        ).all()
        for assignment in assignments:
            assignment.selection_strategy = "inherit"
            assignment.provider_connection_id = None
            assignment.model_id = None
        db.delete(row)
        db.commit()
        if is_chatgpt:
            from backend.app.ai.chatgpt_plan import remove_profile
            remove_profile(connection_id)
    finally:
        if is_chatgpt:
            chatgpt_signin.end_account_removal(connection_id)


@router.get("/models")
def list_models(
    provider: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = select(AIModelCatalog)
    if provider:
        query = query.where(AIModelCatalog.provider == provider)
    rows = db.scalars(query.order_by(AIModelCatalog.provider, AIModelCatalog.display_name)).all()
    result = [
        {
            "provider": row.provider,
            "model_id": row.model_id,
            "display_name": row.display_name,
            "capabilities": row.capabilities,
            "context_window": row.context_window,
            "max_output_tokens": row.max_output_tokens,
            "availability_status": row.availability_status,
        }
        for row in rows if row.provider != "chatgpt"
    ]
    if provider in (None, "chatgpt"):
        from backend.app.ai.chatgpt_plan import load_profile
        connections = db.scalars(select(AIProviderConnection).where(AIProviderConnection.owner_id == owner_id(), AIProviderConnection.provider == "chatgpt")).all()
        for conn in connections:
            try:
                allowed = set(load_profile(conn.id).get("model_ids", []))
            except ProviderError:
                continue
            result.extend({"provider": row.provider, "model_id": row.model_id, "display_name": row.display_name,
                "capabilities": row.capabilities, "context_window": row.context_window,
                "max_output_tokens": row.max_output_tokens, "availability_status": row.availability_status,
                "connection_id": conn.id} for row in rows if row.provider == "chatgpt" and row.model_id in allowed)
    return result


@router.get("/preferences", response_model=PreferencesRead)
def get_preferences(db: Session = Depends(get_db)) -> AIPreference:
    return get_or_create_preferences(db, owner_id())


@router.patch("/preferences", response_model=PreferencesRead)
def patch_preferences(payload: PreferencesPatch, db: Session = Depends(get_db)) -> AIPreference:
    row = get_or_create_preferences(db, owner_id())
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("performance_mode") == "local":
        changes["cloud_allowed"] = False
    connection_id = changes.get("default_connection_id", row.default_connection_id)
    model_id = changes.get("default_model_id", row.default_model_id)
    if connection_id is None and model_id is not None:
        raise HTTPException(status_code=422, detail="Model default memerlukan koneksi default.")
    if connection_id is not None:
        connection = db.get(AIProviderConnection, connection_id)
        if connection is None or connection.owner_id != owner_id():
            raise HTTPException(status_code=422, detail="Koneksi default tidak valid.")
        if model_id is not None:
            if connection.provider == "chatgpt":
                from backend.app.ai.chatgpt_plan import load_profile
                try:
                    if model_id not in load_profile(connection.id).get("model_ids", []):
                        raise HTTPException(status_code=422, detail="Model belum ditemukan untuk akun ChatGPT ini. Tes koneksi terlebih dahulu.")
                except ProviderError as exc:
                    raise HTTPException(status_code=409, detail=str(exc)) from exc
            found = db.scalar(
                select(AIModelCatalog.id).where(
                    AIModelCatalog.provider == connection.provider,
                    AIModelCatalog.model_id == model_id,
                )
            )
            if not found:
                raise HTTPException(
                    status_code=422,
                    detail="Model belum ditemukan pada katalog provider. Tes koneksi terlebih dahulu.",
                )
    for key, value in changes.items():
        setattr(row, key, value)
    row.updated_at = datetime.now(timezone.utc)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/assignments", response_model=list[AssignmentRead])
def list_assignments(db: Session = Depends(get_db)) -> list[AIAgentAssignment]:
    return db.scalars(
        select(AIAgentAssignment)
        .where(AIAgentAssignment.owner_id == owner_id())
        .order_by(AIAgentAssignment.agent_key)
    ).all()


@router.put("/assignments/{agent_key}", response_model=AssignmentRead)
def update_assignment(
    agent_key: str,
    payload: AssignmentWrite,
    db: Session = Depends(get_db),
) -> AIAgentAssignment:
    if agent_key not in AGENT_KEYS:
        raise HTTPException(status_code=404, detail="Agent key tidak dikenal.")
    row = db.scalar(
        select(AIAgentAssignment).where(
            AIAgentAssignment.owner_id == owner_id(),
            AIAgentAssignment.agent_key == agent_key,
        )
    )
    if row is None:
        row = AIAgentAssignment(owner_id=owner_id(), agent_key=agent_key)
    if payload.selection_strategy == "pinned":
        if not payload.provider_connection_id or not payload.model_id:
            raise HTTPException(status_code=422, detail="Model pinned membutuhkan koneksi dan model ID.")
        connection = db.get(AIProviderConnection, payload.provider_connection_id)
        if connection is None or connection.owner_id != owner_id():
            raise HTTPException(status_code=422, detail="Koneksi agent tidak valid.")
        if connection.provider == "chatgpt":
            from backend.app.ai.chatgpt_plan import load_profile
            try:
                if payload.model_id not in load_profile(connection.id).get("model_ids", []):
                    raise HTTPException(status_code=422, detail="Model belum ditemukan untuk akun ChatGPT ini.")
            except ProviderError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
        found = db.scalar(
            select(AIModelCatalog.id).where(
                AIModelCatalog.provider == connection.provider,
                AIModelCatalog.model_id == payload.model_id,
            )
        )
        if not found:
            raise HTTPException(status_code=422, detail="Model belum ada di katalog. Tes koneksi terlebih dahulu.")
        row.provider_connection_id = connection.id
        row.model_id = payload.model_id
    else:
        row.provider_connection_id = None
        row.model_id = None
    row.selection_strategy = payload.selection_strategy
    row.quality_profile = payload.quality_profile
    row.updated_at = datetime.now(timezone.utc)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/usage")
def usage_summary(db: Session = Depends(get_db)) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=30)
    rows = db.scalars(
        select(AIUsageEvent)
        .where(AIUsageEvent.owner_id == owner_id(), AIUsageEvent.created_at >= since)
        .order_by(AIUsageEvent.created_at.desc())
        .limit(200)
    ).all()
    estimated_values = [item.estimated_cost for item in rows if item.estimated_cost is not None]
    return {
        "period_days": 30,
        "request_count": len(rows),
        "input_tokens": sum(item.input_tokens or 0 for item in rows),
        "output_tokens": sum(item.output_tokens or 0 for item in rows),
        "estimated_cost": sum(estimated_values) if estimated_values else None,
        "events": [
            {
                "id": row.id,
                "agent_key": row.agent_key,
                "provider": row.provider,
                "model_id": row.model_id,
                "credential_source": row.credential_source,
                "input_tokens": row.input_tokens,
                "output_tokens": row.output_tokens,
                "latency_ms": row.latency_ms,
                "estimated_cost": row.estimated_cost,
                "created_at": row.created_at,
            }
            for row in rows
        ],
    }


@router.get("/ollama/status")
def ollama_status() -> dict:
    if owner_id() != "local":
        raise HTTPException(403, "Ollama server belum tersedia dalam mode multi-pengguna.")
    base_url = DEFAULT_BASE_URLS["ollama"]
    try:
        response = httpx.get(
            f"{base_url}/api/version",
            timeout=httpx.Timeout(3.0, connect=1.0),
            follow_redirects=False,
        )
        response.raise_for_status()
        return {"available": True, "base_url": base_url, "version": response.json().get("version")}
    except (httpx.HTTPError, ValueError):
        return {"available": False, "base_url": base_url, "version": None}


@router.get("/ollama/models")
def ollama_models(db: Session = Depends(get_db)) -> list[dict]:
    if owner_id() != "local":
        raise HTTPException(403, "Ollama server belum tersedia dalam mode multi-pengguna.")
    connection = db.scalar(
        select(AIProviderConnection).where(
            AIProviderConnection.owner_id == owner_id(),
            AIProviderConnection.provider == "ollama",
            AIProviderConnection.connection_type == "local",
        ).order_by(AIProviderConnection.updated_at.desc())
    )
    try:
        models = get_adapter("ollama").list_models(None, connection.base_url if connection else None)
        saved = refresh_model_catalog(db, connection, models) if connection else models
        return [
            {
                "model_id": item.model_id,
                "display_name": item.display_name,
                "context_window": item.context_window,
            }
            for item in saved
        ]
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/beta-quota")
def beta_quota(db: Session = Depends(get_db)) -> dict:
    if not closed_beta.enabled() or owner_id() == "local":
        return {"enabled": False}
    return closed_beta.remaining(db, owner_id())


@router.post("/generate", response_model=GenerateResponse)
def generate_text(payload: GenerateRequest, db: Session = Depends(get_db)) -> dict:
    project = db.get(ResearchProject, payload.project_id) if payload.project_id else None
    if payload.project_id and (project is None or (owner_id() != "local" and project.owner_id != owner_id())):
        raise HTTPException(status_code=404, detail="Project tidak ditemukan.")
    prefs = get_or_create_preferences(db, owner_id())
    beta_model = closed_beta.sponsored_model()
    # Sponsor only acts as the default when no personal model or pinned assignment is selected.
    assignment = db.scalar(select(AIAgentAssignment).where(
        AIAgentAssignment.owner_id == owner_id(),
        AIAgentAssignment.agent_key == payload.agent_key,
    )) if prefs.mode == "advanced" else None
    use_sponsor = (
        owner_id() != "local" and beta_model and not prefs.default_connection_id
        and not payload.connection_id and not payload.model_id
        and not (assignment and assignment.selection_strategy == "pinned")
        and prefs.performance_mode != "local"
    )
    if use_sponsor:
        connection = AIProviderConnection(owner_id=owner_id(), provider="gemini",
                                          connection_type="beta", label="AI Sponsor Beta")
        model_id = beta_model
    else:
        try:
            connection, model_id = resolve_target(
                db,
                owner_id=owner_id(),
                agent_key=payload.agent_key,
                requested_connection_id=payload.connection_id,
                requested_model_id=payload.model_id,
            )
        except AIRoutingError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    if owner_id() != "local" and connection.connection_type not in {"byok", "beta"}:
        raise HTTPException(403, "Koneksi AI ini tidak tersedia dalam mode multi-pengguna.")
    is_cloud = connection.connection_type in {"managed", "byok", "chatgpt", "beta"}
    if prefs.performance_mode == "local" and is_cloud:
        raise HTTPException(status_code=403, detail="Mode Local Only tidak mengizinkan provider cloud.")
    if is_cloud and not prefs.cloud_allowed:
        raise HTTPException(status_code=403, detail="Pemrosesan cloud belum diizinkan di AI Settings.")
    if is_cloud and prefs.ask_before_cloud and not payload.confirm_cloud_data_transfer:
        raise HTTPException(
            status_code=428,
            detail="Konfirmasi diperlukan sebelum konten dikirim ke provider cloud.",
        )

    request = GenerationRequest(
        model_id=model_id,
        messages=[AIMessage(role=item.role, content=item.content) for item in payload.messages],
        system_instruction=payload.system_instruction,
        max_output_tokens=payload.max_output_tokens,
        temperature=payload.temperature,
    )
    if use_sponsor:
        size = len((payload.system_instruction or "").encode("utf-8"))
        size += sum(len(item.content.encode("utf-8")) for item in payload.messages)
        closed_beta.reserve(db, owner_id(), size, payload.max_output_tokens)
    try:
        result = gateway_generate(db, request=request, connection=connection)
    except (CredentialResolverError, ProviderError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    catalog = db.scalar(
        select(AIModelCatalog).where(
            AIModelCatalog.provider == result.provider,
            AIModelCatalog.model_id == result.model_id,
        )
    )
    estimated_cost = None
    if (
        catalog
        and result.input_tokens is not None
        and result.output_tokens is not None
        and catalog.input_price_per_million is not None
        and catalog.output_price_per_million is not None
    ):
        estimated_cost = (
            result.input_tokens * catalog.input_price_per_million
            + result.output_tokens * catalog.output_price_per_million
        ) / 1_000_000

    request_id = result.request_id or uuid.uuid4().hex
    db.add(
        AIUsageEvent(
            owner_id=owner_id(),
            project_id=payload.project_id,
            agent_key=payload.agent_key,
            provider=result.provider,
            model_id=result.model_id,
            credential_source=connection.connection_type,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            latency_ms=result.latency_ms,
            estimated_cost=estimated_cost,
            pricing_version=catalog.pricing_version if catalog else None,
            request_id=request_id,
        )
    )
    db.commit()
    if result.finish_reason and result.finish_reason.lower() in {"max_tokens", "length", "model_context_window_exceeded", "content_filter", "safety", "refusal", "aborted", "insufficient_system_resource"}:
        raise HTTPException(status_code=502, detail="Jawaban AI terpotong atau dihentikan provider. Draf lama tetap tersimpan; coba lagi atau pilih model lain.")
    if not result.content.strip():
        raise HTTPException(status_code=502, detail="Provider mengembalikan jawaban kosong. Coba lagi atau pilih model lain.")
    return {
        "content": result.content,
        "provider": result.provider,
        "model_id": result.model_id,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "latency_ms": result.latency_ms,
        "estimated_cost": estimated_cost,
        "credential_source": connection.connection_type,
        "request_id": request_id,
    }
