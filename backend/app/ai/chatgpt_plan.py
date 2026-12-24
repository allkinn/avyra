"""ChatGPT plan credentials and inference for the local single-user runtime."""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
import time
import uuid
from pathlib import Path

import httpx
from filelock import FileLock

from backend.app.ai.domain import GenerationRequest, GenerationResult, ModelInfo, ProviderError
from backend.app.core.config import DATA_DIR

TOKEN_URL = "https://auth.openai.com/api/accounts/oauth/token"
DISCOVERY_URL = "https://auth.openai.com/.well-known/openid-configuration"
RESOURCE = "https://api.openai.com/v1"
REQUIRED_SCOPES = {"resource.invoke", "chatgpt.tokens.use.direct"}


def vault_dir() -> Path:
    path = DATA_DIR / "chatgpt-credentials"
    try:
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.is_symlink():
            raise ProviderError("Lokasi credential ChatGPT tidak valid.")
        if os.name == "posix":
            os.chmod(path, 0o700)
    except OSError as exc:
        raise ProviderError("Penyimpanan credential ChatGPT tidak dapat diakses.") from exc
    return path


def _path(connection_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", connection_id):
        raise ProviderError("ID koneksi ChatGPT tidak valid.")
    return vault_dir() / (connection_id + ".json")


def _atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix=".avyra-", dir=path.parent)
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def load_profile(connection_id: str) -> dict:
    try:
        value = json.loads(_path(connection_id).read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("invalid profile")
        return value
    except (OSError, ValueError) as exc:
        raise ProviderError("Koneksi ChatGPT belum tersedia. Hubungkan kembali akun.") from exc


def save_profile(connection_id: str, value: dict) -> None:
    _atomic_json(_path(connection_id), value)


def remove_profile(connection_id: str) -> None:
    _path(connection_id).unlink(missing_ok=True)


def host_id() -> str:
    path = vault_dir() / "host.json"
    with FileLock(str(path) + ".lock", timeout=10):
        if path.exists():
            value = json.loads(path.read_text(encoding="utf-8"))["host_id"]
            if not isinstance(value, str) or not value.startswith("urn:uuid:"):
                raise ProviderError("Identitas instalasi ChatGPT tidak valid.")
            return value
        value = "urn:uuid:" + str(uuid.uuid4())
        _atomic_json(path, {"host_id": value})
        return value


def _token_request(payload: dict) -> dict:
    try:
        response = httpx.post(TOKEN_URL, data=payload, timeout=20, follow_redirects=False)
        if not response.is_success:
            raise ProviderError("Sesi ChatGPT tidak dapat diperbarui. Hubungkan kembali akun.")
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("invalid token response")
        return data
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError("Tidak dapat menghubungi layanan autentikasi ChatGPT.") from exc


def access_token(connection_id: str) -> str:
    # A file lock coordinates rotating refresh tokens across local processes.
    with FileLock(str(_path(connection_id)) + ".lock", timeout=30):
        profile = load_profile(connection_id)
        if not REQUIRED_SCOPES.issubset(set(profile.get("scopes", []))) or not profile.get(
            "access_token"
        ):
            raise ProviderError("Izin paket ChatGPT belum aktif. Hubungkan kembali akun.")
        if float(profile.get("expires_at", 0)) > time.time() + 90:
            return profile["access_token"]
        refresh = profile.get("refresh_token")
        if not refresh or not profile.get("client_id"):
            raise ProviderError("Sesi ChatGPT habis. Hubungkan kembali akun.")
        data = _token_request(
            {
                "grant_type": "refresh_token",
                "client_id": profile["client_id"],
                "refresh_token": refresh,
                "resource": RESOURCE,
            }
        )
        new_token, new_refresh, expires = (
            data.get("access_token"),
            data.get("refresh_token"),
            data.get("expires_in"),
        )
        if (
            not isinstance(new_token, str)
            or not new_token
            or not isinstance(new_refresh, str)
            or not new_refresh
            or not isinstance(expires, (int, float))
            or isinstance(expires, bool)
            or not math.isfinite(expires)
            or expires <= 0
        ):
            raise ProviderError(
                "Respons pembaruan sesi ChatGPT tidak lengkap. Hubungkan kembali akun."
            )
        new_scopes = data.get("scope")
        scopes = new_scopes.split() if isinstance(new_scopes, str) else profile["scopes"]
        if not REQUIRED_SCOPES.issubset(set(scopes)):
            raise ProviderError("Izin paket ChatGPT tidak lagi tersedia. Hubungkan kembali akun.")
        profile.update(
            access_token=new_token,
            refresh_token=new_refresh,
            expires_at=time.time() + expires,
            scopes=scopes,
        )
        save_profile(connection_id, profile)
        return new_token


def list_models(connection_id: str) -> list[ModelInfo]:
    token = access_token(connection_id)
    try:
        response = httpx.get(
            RESOURCE + "/models",
            headers={"Authorization": "Bearer " + token},
            timeout=20,
            follow_redirects=False,
        )
        _check_status(response)
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("invalid model catalog")
        rows = data.get("models")
        if not isinstance(rows, list):
            raise ValueError("invalid model catalog")
        models = []
        seen = set()
        for item in rows:
            if not isinstance(item, dict) or item.get("visibility") != "list":
                continue
            slug = item.get("slug")
            if not isinstance(slug, str) or not slug.strip() or len(slug) > 180 or slug in seen:
                continue
            seen.add(slug)
            name = item.get("display_name")
            name = name[:180] if isinstance(name, str) and name.strip() else slug
            models.append(
                ModelInfo(
                    slug,
                    name,
                    {
                        "text_input": True,
                        "text_output": True,
                        "streaming": True,
                        "metadata_verified": False,
                    },
                )
            )
        # This list is scoped to the connection and used to avoid mixing account catalogs.
        with FileLock(str(_path(connection_id)) + ".lock", timeout=30):
            profile = load_profile(connection_id)
            if profile.get("access_token") != token:
                raise ProviderError("Sesi ChatGPT berubah. Tes koneksi kembali setelah login.")
            profile["model_ids"] = [m.model_id for m in models]
            save_profile(connection_id, profile)
        return models
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise ProviderError(
            "Tidak dapat mengambil model akun ChatGPT. Coba tes koneksi lagi."
        ) from exc


def _check_status(response: httpx.Response) -> None:
    if response.is_success:
        return
    if response.status_code in (401, 403):
        raise ProviderError("Akses ChatGPT ditolak. Periksa izin akun atau hubungkan kembali.")
    if response.status_code == 429:
        raise ProviderError(
            "Batas penggunaan ChatGPT tercapai. Periksa ChatGPT Settings → Usage.", retryable=True
        )
    raise ProviderError(
        f"Permintaan ChatGPT gagal (HTTP {response.status_code}).",
        retryable=response.status_code >= 500,
    )


def generate(connection_id: str, request: GenerationRequest) -> GenerationResult:
    token = access_token(connection_id)
    profile = load_profile(connection_id)
    if request.model_id not in profile.get("model_ids", []):
        raise ProviderError("Model tidak ada dalam daftar akun ini. Tes koneksi ChatGPT lagi.")
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    body = {
        "model": request.model_id,
        "input": messages,
        "store": False,
        "stream": True,
    }
    if request.system_instruction:
        body["instructions"] = request.system_instruction
    started = time.perf_counter()
    chunks = []
    total_length = 0
    completed = None
    try:
        with httpx.stream(
            "POST",
            RESOURCE + "/responses",
            headers={"Authorization": "Bearer " + token, "Accept": "text/event-stream"},
            json=body,
            timeout=httpx.Timeout(180, connect=10),
            follow_redirects=False,
        ) as response:
            _check_status(response)
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if not raw or raw == "[DONE]":
                    continue
                event = json.loads(raw)
                if not isinstance(event, dict):
                    raise ValueError("invalid stream event")
                kind = event.get("type")
                if kind == "response.output_text.delta":
                    delta = event.get("delta", "")
                    if not isinstance(delta, str) or total_length + len(delta) > 300000:
                        raise ProviderError("Respons ChatGPT terlalu panjang atau tidak valid.")
                    chunks.append(delta)
                    total_length += len(delta)
                elif kind in {"response.failed", "response.incomplete", "error"}:
                    raise ProviderError("Respons ChatGPT tidak selesai. Coba lagi.")
                elif kind == "response.completed":
                    completed = event.get("response") or {}
                    if not isinstance(completed, dict):
                        raise ValueError("invalid response event")
                    break
        if completed is None or completed.get("status", "completed") != "completed":
            raise ProviderError("Respons ChatGPT terputus sebelum selesai. Coba lagi.")
        if not chunks:
            raise ProviderError("ChatGPT tidak mengembalikan teks. Coba lagi.")
        usage = completed.get("usage") or {}
        return GenerationResult(
            "".join(chunks),
            "chatgpt",
            request.model_id,
            usage.get("input_tokens"),
            usage.get("output_tokens"),
            "completed",
            int((time.perf_counter() - started) * 1000),
            completed.get("id"),
        )
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise ProviderError("Koneksi atau respons ChatGPT bermasalah. Coba lagi.") from exc


def revoke_profile(profile: dict) -> bool:
    refresh = profile.get("refresh_token")
    if not refresh:
        return not bool(profile.get("access_token"))
    for attempt in range(2):
        try:
            meta = httpx.get(DISCOVERY_URL, timeout=5, follow_redirects=False)
            meta.raise_for_status()
            endpoint = meta.json().get("revocation_endpoint")
            if not isinstance(endpoint, str) or not endpoint.startswith("https://auth.openai.com/"):
                return False
            result = httpx.post(
                endpoint,
                data={
                    "token": refresh,
                    "token_type_hint": "refresh_token",
                    "client_id": profile["client_id"],
                },
                timeout=5,
                follow_redirects=False,
            )
            if result.status_code == 200:
                return True
            if result.status_code < 500:
                return False
        except (httpx.HTTPError, ValueError, KeyError):
            pass
        if attempt == 0:
            time.sleep(0.25)
    return False


def sign_out(connection_id: str) -> bool:
    with FileLock(str(_path(connection_id)) + ".lock", timeout=30):
        profile = load_profile(connection_id)
        revoked = revoke_profile(profile)
        for key in (
            "access_token",
            "refresh_token",
            "id_token",
            "expires_at",
            "scopes",
            "model_ids",
        ):
            profile.pop(key, None)
        save_profile(connection_id, profile)
        return revoked
