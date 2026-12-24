"""Local-only OAuth authorization with an isolated loopback callback listener."""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import math
import re
import secrets
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
import jwt
from filelock import FileLock

from backend.app.ai import chatgpt_plan
from backend.app.ai.domain import ProviderError
from backend.app.core.database import SessionLocal
from backend.app.models.ai_gateway import AIProviderConnection

AUTHORIZE_URL = "https://auth.openai.com/api/accounts/authorize"
JWKS_URL = "https://auth.openai.com/.well-known/jwks.json"
ISSUER = "https://auth.openai.com"
SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
MAX_ATTEMPT_SECONDS = 300
_attempts: dict[str, dict] = {}
_attempts_lock = threading.Lock()
_signouts: set[str] = set()


def require_local(request) -> None:
    try:
        if not request.client or not ipaddress.ip_address(request.client.host).is_loopback:
            raise ValueError("not loopback")
        host = urlparse("http://" + request.headers.get("host", "")).hostname
        origin = request.headers.get("origin")
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("invalid host")
        if origin:
            parsed = urlparse(origin)
            if parsed.scheme not in {"http", "https"} or parsed.hostname not in {
                "127.0.0.1",
                "localhost",
                "::1",
            }:
                raise ValueError("invalid origin")
    except ValueError as exc:
        raise ProviderError(
            "Login ChatGPT hanya tersedia melalui AVYRA di perangkat lokal."
        ) from exc


def validate_identity(token: str, client_id: str, nonce: str) -> dict:
    try:
        header = jwt.get_unverified_header(token)
        if (
            header.get("alg") != "RS256"
            or not isinstance(header.get("kid"), str)
            or not header["kid"]
        ):
            raise jwt.InvalidTokenError("invalid signing header")
        key = jwt.PyJWKClient(JWKS_URL, timeout=10).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=client_id,
            options={"require": ["iss", "aud", "sub", "exp", "iat", "nonce"]},
            leeway=5,
        )
        if not isinstance(claims.get("nonce"), str) or not hmac.compare_digest(
            claims["nonce"].encode(), nonce.encode()
        ):
            raise jwt.InvalidTokenError("nonce mismatch")
        if not isinstance(claims.get("sub"), str) or not claims["sub"].strip():
            raise jwt.InvalidTokenError("invalid subject")
        if "sid" in claims and (not isinstance(claims["sid"], str) or not claims["sid"].strip()):
            raise jwt.InvalidTokenError("invalid session")
        audiences = claims.get("aud")
        if ((isinstance(audiences, list) and len(audiences) > 1) or "azp" in claims) and claims.get(
            "azp"
        ) != client_id:
            raise jwt.InvalidTokenError("invalid authorized party")
        return claims
    except (jwt.PyJWTError, OSError, ValueError) as exc:
        raise ProviderError("Identitas ChatGPT tidak dapat diverifikasi. Coba login lagi.") from exc


def exchange(
    code: str, client_id: str, verifier: str, redirect_uri: str, nonce: str, previous: dict | None
) -> dict:
    data: dict = {}
    try:
        response = httpx.post(
            chatgpt_plan.TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": code,
                "code_verifier": verifier,
                "redirect_uri": redirect_uri,
                "resource": chatgpt_plan.RESOURCE,
            },
            timeout=20,
            follow_redirects=False,
        )
        if not response.is_success:
            raise ProviderError("Login ChatGPT gagal ditukar. Mulai login kembali.")
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("invalid token response")
        token = data.get("id_token")
        if not isinstance(token, str):
            raise ProviderError("Respons login ChatGPT tidak lengkap.")
        identity = validate_identity(token, client_id, nonce)
        if previous and (
            identity["sub"] != previous.get("subject") or identity["iss"] != previous.get("issuer")
        ):
            raise ProviderError(
                "Akun yang dipilih berbeda dari koneksi sebelumnya. Gunakan akun yang sesuai atau tambah koneksi baru."
            )
        scopes = data.get("scope", "")
        scopes = scopes.split() if isinstance(scopes, str) else []
        if not chatgpt_plan.REQUIRED_SCOPES.issubset(set(scopes)):
            raise ProviderError(
                "Izin memakai paket ChatGPT belum diberikan. Login kembali dan berikan izin."
            )
        access = data.get("access_token")
        expires = data.get("expires_in")
        if (
            not isinstance(access, str)
            or not access
            or not isinstance(expires, (int, float))
            or isinstance(expires, bool)
            or not math.isfinite(expires)
            or expires <= 0
            or str(data.get("token_type", "")).lower() != "bearer"
        ):
            raise ProviderError("Respons login ChatGPT tidak lengkap.")
        return {
            "client_id": client_id,
            "issuer": identity["iss"],
            "subject": identity["sub"],
            "email": str(identity.get("email") or "")[:200],
            "name": str(identity.get("name") or "")[:100],
            "access_token": access,
            "refresh_token": data.get("refresh_token"),
            "id_token": token,
            "scopes": scopes,
            "expires_at": time.time() + expires,
            "model_ids": [],
        }
    except ProviderError as exc:
        refresh = data.get("refresh_token")
        if isinstance(refresh, str) and refresh:
            revoked = chatgpt_plan.revoke_profile(
                {"refresh_token": refresh, "client_id": client_id}
            )
            if not revoked:
                raise ProviderError(
                    str(exc)
                    + " Pencabutan sesi belum terkonfirmasi; periksa koneksi di ChatGPT Settings."
                ) from exc
        raise
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise ProviderError(
            "Tidak dapat menyelesaikan login ChatGPT. Periksa jaringan dan coba lagi."
        ) from exc


def _status(attempt: dict, state: str, message: str = "", connection_id: str | None = None):
    with _attempts_lock:
        if attempt["cancelled"]:
            return
        attempt.update(status=state, message=message, connection_id=connection_id)


def start(existing_id: str | None = None) -> dict:
    previous = chatgpt_plan.load_profile(existing_id) if existing_id else None
    if previous and not previous.get("client_id"):
        raise ProviderError("Pendaftaran akun ChatGPT tidak ditemukan.")
    installation_host_id = chatgpt_plan.host_id()
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    attempt_id = secrets.token_urlsafe(32)
    attempt = {
        "status": "pending",
        "message": "",
        "connection_id": None,
        "existing_id": existing_id,
        "created": time.monotonic(),
        "cancelled": False,
    }
    with _attempts_lock:
        expired = [
            k
            for k, v in _attempts.items()
            if time.monotonic() - v["created"] > MAX_ATTEMPT_SECONDS + 60
        ]
        for k in expired:
            del _attempts[k]
        if sum(v["status"] in {"pending", "processing"} for v in _attempts.values()) >= 3:
            raise ProviderError(
                "Terlalu banyak proses login. Selesaikan atau batalkan login sebelumnya."
            )
        if existing_id and existing_id in _signouts:
            raise ProviderError("Akun sedang dikeluarkan. Tunggu sebelum login kembali.")
        if existing_id and any(
            v["existing_id"] == existing_id and v["status"] in {"pending", "processing"}
            for v in _attempts.values()
        ):
            raise ProviderError(
                "Login untuk akun ini masih berlangsung. Selesaikan atau batalkan login sebelumnya."
            )
        _attempts[attempt_id] = attempt
    finished = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # Never log callback query strings containing authorization codes.

        def do_GET(self):
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query, keep_blank_values=True)
            valid = (
                parsed.path == "/auth/callback"
                and len(query.get("state", [])) == 1
                and hmac.compare_digest(query["state"][0].encode(), state.encode())
            )
            if not valid:
                self.send_error(400, "Permintaan tidak valid")
                return
            with _attempts_lock:
                if attempt["status"] != "pending":
                    self.send_error(400, "Login sudah selesai atau dibatalkan")
                    return
                attempt["status"] = "processing"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'"
            )
            self.end_headers()
            try:
                self.wfile.write(
                    b"<html><body><h2>Kembali ke AVYRA</h2><p>Hasil login akan muncul di AI Settings. Tab ini boleh ditutup.</p></body></html>"
                )
            except (BrokenPipeError, ConnectionResetError):
                pass
            if query.get("error"):
                _status(attempt, "cancelled", "Login dibatalkan atau izin ditolak.")
                finished.set()
                return
            code = query.get("code", [])
            received = query.get("client_id", [])
            expected = previous.get("client_id") if previous else None
            if (
                len(code) != 1
                or not code[0]
                or len(code[0]) > 4096
                or len(received) > 1
                or (not expected and (len(received) != 1 or not received[0]))
                or (expected and received and received[0] != expected)
            ):
                _status(attempt, "error", "Respons login tidak lengkap. Coba lagi.")
                finished.set()
                return
            client_id = expected or received[0]
            if client_id == "dynamic_agent_client" or not re.fullmatch(
                r"[A-Za-z0-9._:-]{1,256}", client_id
            ):
                _status(attempt, "error", "Registrasi login tidak lengkap. Coba lagi.")
                finished.set()
                return
            _status(attempt, "processing", "Memverifikasi akun...")
            finished.set()

            def complete():
                connection_id = existing_id or uuid.uuid4().hex
                profile = None
                committed = False
                try:
                    profile = exchange(code[0], client_id, verifier, redirect_uri, nonce, previous)
                    with _attempts_lock:
                        if attempt["cancelled"]:
                            threading.Thread(
                                target=chatgpt_plan.revoke_profile, args=(profile,), daemon=True
                            ).start()
                            return
                        with (
                            FileLock(str(chatgpt_plan._path(connection_id)) + ".lock", timeout=30),
                            SessionLocal() as db,
                        ):
                            row = (
                                db.get(AIProviderConnection, connection_id) if existing_id else None
                            )
                            if existing_id and (
                                row is None or row.provider != "chatgpt" or row.owner_id != "local"
                            ):
                                raise ProviderError("Koneksi sebelumnya tidak ditemukan.")
                            if row is None:
                                row = AIProviderConnection(
                                    id=connection_id,
                                    owner_id="local",
                                    provider="chatgpt",
                                    connection_type="chatgpt",
                                    label="ChatGPT · "
                                    + (profile["email"][:88] or "Akun")
                                    + " · "
                                    + connection_id[:6],
                                    connection_status="pending",
                                )
                            row.connection_status = "pending"
                            row.last_test_message = (
                                "Login berhasil. Tes koneksi untuk memuat model."
                            )
                            # Save only after identity and scopes are verified.
                            chatgpt_plan.save_profile(connection_id, profile)
                            try:
                                db.add(row)
                                db.commit()
                                committed = True
                            except Exception:
                                if previous:
                                    chatgpt_plan.save_profile(connection_id, previous)
                                else:
                                    chatgpt_plan.remove_profile(connection_id)
                                raise
                        attempt.update(
                            status="complete",
                            message="Login berhasil. Tes koneksi untuk memuat model.",
                            connection_id=connection_id,
                        )
                except ProviderError as exc:
                    message = str(exc)
                    if profile and not committed and not chatgpt_plan.revoke_profile(profile):
                        message += " Pencabutan sesi belum terkonfirmasi; periksa koneksi di ChatGPT Settings."
                    _status(attempt, "error", message)
                except Exception:
                    message = "Login belum bisa disimpan. Coba lagi."
                    if profile and not committed and not chatgpt_plan.revoke_profile(profile):
                        message += " Pencabutan sesi belum terkonfirmasi; periksa koneksi di ChatGPT Settings."
                    _status(attempt, "error", message)

            threading.Thread(target=complete, daemon=True).start()

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.timeout = 1
        server.daemon_threads = True
    except OSError as exc:
        _status(attempt, "error", "Listener login tidak dapat dibuka.")
        raise ProviderError("Listener login tidak dapat dibuka di perangkat ini.") from exc
    attempt["finished"] = finished
    redirect_uri = f"http://127.0.0.1:{server.server_port}/auth/callback"
    params = {
        "client_id": previous["client_id"] if previous else "dynamic_agent_client",
        "ext_agent_host_id": installation_host_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": SCOPES,
        "resource": chatgpt_plan.RESOURCE,
        "state": state,
        "nonce": nonce,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
    }
    if not previous:
        params["agent_name_hint"] = "AVYRA"
    if previous and previous.get("email"):
        params["login_hint"] = previous["email"]

    def listen():
        try:
            while (
                not finished.is_set()
                and time.monotonic() - attempt["created"] < MAX_ATTEMPT_SECONDS
            ):
                server.handle_request()
            if not finished.is_set():
                _status(attempt, "error", "Waktu login habis. Coba lagi.")
        finally:
            server.server_close()

    threading.Thread(target=listen, daemon=True).start()
    return {"attempt_id": attempt_id, "authorize_url": AUTHORIZE_URL + "?" + urlencode(params)}


def status(attempt_id: str) -> dict | None:
    with _attempts_lock:
        item = _attempts.get(attempt_id)
        return (
            {
                "status": item["status"],
                "message": item["message"],
                "connection_id": item["connection_id"],
            }
            if item
            else None
        )


def begin_account_removal(connection_id: str) -> None:
    with _attempts_lock:
        if connection_id in _signouts:
            raise ProviderError("Akun sedang dikeluarkan. Tunggu sampai proses selesai.")
        if any(
            item["existing_id"] == connection_id and item["status"] in {"pending", "processing"}
            for item in _attempts.values()
        ):
            raise ProviderError(
                "Login untuk akun ini masih berlangsung. Selesaikan atau batalkan login terlebih dahulu."
            )
        _signouts.add(connection_id)


def end_account_removal(connection_id: str) -> None:
    with _attempts_lock:
        _signouts.discard(connection_id)


def cancel(attempt_id: str) -> bool:
    with _attempts_lock:
        item = _attempts.get(attempt_id)
        if not item or item["status"] != "pending":
            return False
        item["cancelled"] = True
        item["status"] = "cancelled"
        item["message"] = "Login dibatalkan."
        if "finished" in item:
            item["finished"].set()
        return True
