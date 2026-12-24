from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app.ai.credentials import CredentialResolverError, resolve_api_key
from backend.app.ai.domain import GenerationRequest, GenerationResult, ProviderError
from backend.app.ai.providers import get_adapter
from backend.app.models.ai_gateway import AIAgentAssignment, AIModelCatalog, AIPreference, AIProviderConnection

LOCAL_OWNER_ID = "local"
AGENT_KEYS = {"discovery", "profile_synthesizer", "topic_research", "literature_analyst", "proposal_writer", "academic_reviewer", "revision"}

class AIRoutingError(RuntimeError):
    pass

def get_or_create_preferences(db: Session, owner_id: str = LOCAL_OWNER_ID) -> AIPreference:
    row = db.get(AIPreference, owner_id)
    if row is None:
        row = AIPreference(owner_id=owner_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row

def refresh_model_catalog(db: Session, connection: AIProviderConnection, models: list) -> list[AIModelCatalog]:
    saved = []
    for item in models:
        row = db.scalar(select(AIModelCatalog).where(AIModelCatalog.provider == connection.provider, AIModelCatalog.model_id == item.model_id))
        if row is None:
            row = AIModelCatalog(provider=connection.provider, model_id=item.model_id, display_name=item.display_name)
        row.display_name = item.display_name
        row.capabilities = item.capabilities
        row.context_window = item.context_window
        row.max_output_tokens = item.max_output_tokens
        row.availability_status = "discovered"
        db.add(row)
        saved.append(row)
    db.commit()
    for row in saved:
        db.refresh(row)
    return saved

def resolve_target(db: Session, *, owner_id: str, agent_key: str, requested_connection_id: str | None = None, requested_model_id: str | None = None) -> tuple[AIProviderConnection, str]:
    prefs = get_or_create_preferences(db, owner_id)
    if bool(requested_connection_id) != bool(requested_model_id):
        raise AIRoutingError("connection_id dan model_id harus diberikan bersamaan.")
    if requested_connection_id and requested_model_id:
        conn = db.get(AIProviderConnection, requested_connection_id)
        if conn is None or conn.owner_id != owner_id:
            raise AIRoutingError("Koneksi AI tidak ditemukan.")
        return conn, requested_model_id
    if prefs.mode == "advanced":
        assignment = db.scalar(select(AIAgentAssignment).where(AIAgentAssignment.owner_id == owner_id, AIAgentAssignment.agent_key == agent_key))
        if assignment and assignment.selection_strategy == "pinned":
            conn = db.get(AIProviderConnection, assignment.provider_connection_id)
            if conn is None or conn.owner_id != owner_id or not assignment.model_id:
                raise AIRoutingError("Penugasan model agent tidak valid. Periksa AI Settings.")
            return conn, assignment.model_id
    if prefs.performance_mode == "local":
        conn = db.scalar(select(AIProviderConnection).where(
            AIProviderConnection.owner_id == owner_id,
            AIProviderConnection.provider == "ollama",
            AIProviderConnection.connection_type == "local",
            AIProviderConnection.connection_status == "connected",
        ).order_by(AIProviderConnection.updated_at.desc()))
        if conn is None:
            raise AIRoutingError("Local Only aktif, tetapi belum ada koneksi Ollama yang berhasil diuji.")
        model_id = prefs.default_model_id if prefs.default_connection_id == conn.id else None
        if not model_id:
            model_id = db.scalar(select(AIModelCatalog.model_id).where(AIModelCatalog.provider == "ollama").order_by(AIModelCatalog.discovered_at.desc()))
        if not model_id:
            raise AIRoutingError("Belum ada model Ollama. Refresh daftar model di AI Settings.")
        return conn, model_id
    conn = db.get(AIProviderConnection, prefs.default_connection_id) if prefs.default_connection_id else None
    if conn is None or conn.owner_id != owner_id or not prefs.default_model_id:
        raise AIRoutingError("Pilih koneksi dan model default terlebih dahulu di AI Settings.")
    return conn, prefs.default_model_id

def generate(db: Session, *, request: GenerationRequest, connection: AIProviderConnection) -> GenerationResult:
    try:
        if connection.provider == "chatgpt" and connection.connection_type == "chatgpt":
            from backend.app.ai.chatgpt_plan import generate as generate_chatgpt
            return generate_chatgpt(connection.id, request)
        return get_adapter(connection.provider).generate(resolve_api_key(connection), request, connection.base_url)
    except (CredentialResolverError, ProviderError):
        raise
    except Exception as exc:
        raise ProviderError("Terjadi kesalahan internal saat menjalankan model AI.") from exc
