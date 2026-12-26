from __future__ import annotations
import os
from backend.app.ai.crypto import CredentialEncryptionError, decrypt_secret
from backend.app.models.ai_gateway import AIProviderConnection

MANAGED_ENV_KEYS = {
    "openai": "AVYRA_OPENAI_API_KEY",
    "anthropic": "AVYRA_ANTHROPIC_API_KEY",
    "gemini": "AVYRA_GEMINI_API_KEY",
    "deepseek": "AVYRA_DEEPSEEK_API_KEY",
}

class CredentialResolverError(RuntimeError):
    pass

def resolve_api_key(connection: AIProviderConnection) -> str | None:
    if connection.connection_type == "beta":
        from backend.app.services.closed_beta import sponsored_model
        value = os.getenv("AVYRA_BETA_API_KEY", "").strip()
        if connection.provider != "gemini" or not sponsored_model() or not value:
            raise CredentialResolverError("AI sponsor beta belum dikonfigurasi.")
        return value
    if connection.connection_type == "local":
        return None
    if connection.connection_type == "managed":
        env_name = MANAGED_ENV_KEYS.get(connection.provider)
        value = os.getenv(env_name, "").strip() if env_name else ""
        if not value:
            raise CredentialResolverError(f"API key managed untuk {connection.provider} belum tersedia di backend.")
        return value
    if connection.connection_type == "byok":
        if not connection.encrypted_secret:
            raise CredentialResolverError("API key BYOK belum tersimpan.")
        try:
            return decrypt_secret(connection.encrypted_secret, connection.encryption_key_version)
        except CredentialEncryptionError as exc:
            raise CredentialResolverError(str(exc)) from exc
    raise CredentialResolverError("Jenis credential tidak didukung.")
