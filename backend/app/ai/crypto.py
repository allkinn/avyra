from __future__ import annotations
import base64
import os
import secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

AAD = b"avyra-ai-credential:v1"
VERSION = "v1"

class CredentialEncryptionError(RuntimeError):
    pass

def generate_master_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")

def _master_key() -> bytes:
    value = os.getenv("AVYRA_CREDENTIALS_MASTER_KEY", "").strip()
    if not value:
        raise CredentialEncryptionError("AVYRA_CREDENTIALS_MASTER_KEY belum dikonfigurasi di backend .env.")
    try:
        raw = base64.urlsafe_b64decode(value + ("=" * (-len(value) % 4)))
    except Exception as exc:
        raise CredentialEncryptionError("Master key credential tidak valid.") from exc
    if len(raw) != 32:
        raise CredentialEncryptionError("Master key credential harus berukuran 32 byte.")
    return raw

def encrypt_secret(secret: str) -> tuple[str, str]:
    if not secret:
        raise CredentialEncryptionError("API key kosong.")
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(_master_key()).encrypt(nonce, secret.encode("utf-8"), AAD)
    return VERSION + ":" + base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii"), VERSION

def decrypt_secret(value: str, version: str | None) -> str:
    if version != VERSION or not value.startswith(VERSION + ":"):
        raise CredentialEncryptionError("Versi credential terenkripsi tidak didukung.")
    try:
        payload = base64.urlsafe_b64decode(value.split(":", 1)[1])
        plaintext = AESGCM(_master_key()).decrypt(payload[:12], payload[12:], AAD)
        return plaintext.decode("utf-8")
    except CredentialEncryptionError:
        raise
    except Exception as exc:
        raise CredentialEncryptionError("Credential tidak dapat dibuka. Periksa master key backend.") from exc
