from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy.orm import sessionmaker

from backend.app.ai import chatgpt_plan, chatgpt_signin
from backend.app.ai.domain import AIMessage, GenerationRequest, GenerationResult, ProviderError
from backend.app.core.database import get_db
from backend.app.models.ai_gateway import AIModelCatalog, AIProviderConnection


@pytest.fixture
def vault(tmp_path, monkeypatch):
    monkeypatch.setattr(chatgpt_plan, "DATA_DIR", tmp_path)
    return tmp_path


def profile(**extra):
    return {
        "client_id": "client-a",
        "subject": "user-a",
        "issuer": "https://auth.openai.com",
        "email": "a@example.test",
        "access_token": "access-secret",
        "refresh_token": "refresh-secret",
        "id_token": "identity-secret",
        "scopes": ["resource.invoke", "chatgpt.tokens.use.direct"],
        "expires_at": time.time() + 3600,
        "model_ids": ["model-a"],
        **extra,
    }


def test_identity_verification_rejects_wrong_nonce_audience_and_signature(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        chatgpt_signin.jwt,
        "PyJWKClient",
        lambda *a, **kw: SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=key.public_key())
        ),
    )
    claims = {
        "iss": "https://auth.openai.com",
        "aud": "client-a",
        "sub": "user-a",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "nonce": "expected",
    }
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})
    assert chatgpt_signin.validate_identity(token, "client-a", "expected")["sub"] == "user-a"
    with pytest.raises(ProviderError):
        chatgpt_signin.validate_identity(token, "client-a", "wrong")
    with pytest.raises(ProviderError):
        chatgpt_signin.validate_identity(token, "wrong", "expected")
    forged = jwt.encode(claims, other, algorithm="RS256", headers={"kid": "test"})
    with pytest.raises(ProviderError):
        chatgpt_signin.validate_identity(forged, "client-a", "expected")


def test_exchange_requires_plan_scope_and_same_identity(monkeypatch):
    monkeypatch.setattr(
        chatgpt_signin,
        "validate_identity",
        lambda *args: {
            "sub": "user-a",
            "iss": "https://auth.openai.com",
            "email": "a@example.test",
        },
    )
    body = {
        "id_token": "id",
        "access_token": "access",
        "token_type": "Bearer",
        "expires_in": 3600,
        "scope": "openid profile",
    }
    monkeypatch.setattr(
        chatgpt_signin.httpx,
        "post",
        lambda *a, **kw: SimpleNamespace(is_success=True, json=lambda: body),
    )
    with pytest.raises(ProviderError, match="Izin"):
        chatgpt_signin.exchange(
            "code", "client-a", "verifier", "http://127.0.0.1:1/auth/callback", "nonce", None
        )
    body["scope"] = "openid resource.invoke chatgpt.tokens.use.direct"
    with pytest.raises(ProviderError, match="berbeda"):
        chatgpt_signin.exchange(
            "code",
            "client-a",
            "verifier",
            "http://127.0.0.1:1/auth/callback",
            "nonce",
            {"subject": "other", "issuer": "https://auth.openai.com"},
        )
    result = chatgpt_signin.exchange(
        "code", "client-a", "verifier", "http://127.0.0.1:1/auth/callback", "nonce", None
    )
    assert result["subject"] == "user-a" and result["client_id"] == "client-a"


def test_callback_binds_state_and_never_saves_before_validation(client, vault, monkeypatch):
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    monkeypatch.setattr(
        chatgpt_signin, "SessionLocal", sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    )
    captured = []

    def exchange(code, client_id, verifier, redirect, nonce, previous):
        captured.append((code, client_id, verifier, redirect, nonce))
        return profile(client_id=client_id)

    monkeypatch.setattr(chatgpt_signin, "exchange", exchange)
    item = chatgpt_signin.start()
    params = parse_qs(urlparse(item["authorize_url"]).query)
    redirect = params["redirect_uri"][0]
    with httpx.Client(trust_env=False, timeout=5) as browser:
        assert (
            browser.get(
                redirect, params={"code": "ignored", "state": "wrong", "client_id": "new-client"}
            ).status_code
            == 400
        )
        assert chatgpt_signin.status(item["attempt_id"])["status"] == "pending"
        assert (
            browser.get(
                redirect,
                params={
                    "code": "one-time",
                    "state": params["state"][0],
                    "client_id": "issued-client",
                },
            ).status_code
            == 200
        )
    for _ in range(100):
        state = chatgpt_signin.status(item["attempt_id"])
        if state["status"] != "processing":
            break
        time.sleep(0.02)
    assert state["status"] == "complete"
    assert captured[0][1] == "issued-client"
    saved = chatgpt_plan.load_profile(state["connection_id"])
    assert saved["access_token"] == "access-secret"
    assert "access-secret" not in json.dumps(state)
    if os.name == "posix":
        assert (chatgpt_plan._path(state["connection_id"]).stat().st_mode & 0o777) == 0o600
    generator.close()


def test_refresh_is_serialized_and_updates_rotating_token(vault, monkeypatch):
    connection_id = "a" * 32
    chatgpt_plan.save_profile(connection_id, profile(expires_at=0))
    calls = []

    def renew(payload):
        calls.append(payload)
        time.sleep(0.05)
        return {"access_token": "new-access", "refresh_token": "new-refresh", "expires_in": 3600}

    monkeypatch.setattr(chatgpt_plan, "_token_request", renew)
    with ThreadPoolExecutor(max_workers=6) as pool:
        result = list(pool.map(lambda _: chatgpt_plan.access_token(connection_id), range(6)))
    assert result == ["new-access"] * 6
    assert len(calls) == 1
    assert calls[0]["client_id"] == "client-a"
    assert chatgpt_plan.load_profile(connection_id)["refresh_token"] == "new-refresh"


def test_inference_requires_completion_and_uses_documented_contract(vault, monkeypatch):
    connection_id = "b" * 32
    chatgpt_plan.save_profile(connection_id, profile())
    events = [
        {"type": "response.output_text.delta", "delta": "Halo "},
        {"type": "response.output_text.delta", "delta": "dunia"},
        {
            "type": "response.completed",
            "response": {
                "status": "completed",
                "id": "resp-1",
                "usage": {"input_tokens": 4, "output_tokens": 3},
            },
        },
    ]
    captured = {}

    class Stream:
        is_success = True

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def iter_lines(self):
            return iter(["data: " + json.dumps(x) for x in events])

    def stream(method, url, **kwargs):
        captured.update(method=method, url=url, **kwargs)
        return Stream()

    monkeypatch.setattr(chatgpt_plan.httpx, "stream", stream)
    request = GenerationRequest(
        model_id="model-a",
        messages=[AIMessage(role="user", content="hello")],
        system_instruction="Ikuti petunjuk ini",
        max_output_tokens=256,
        temperature=0.2,
    )
    result = chatgpt_plan.generate(connection_id, request)
    assert result.content == "Halo dunia" and result.input_tokens == 4
    assert captured["url"] == "https://api.openai.com/v1/responses"
    assert captured["json"]["store"] is False and captured["json"]["stream"] is True
    assert captured["json"]["instructions"] == "Ikuti petunjuk ini"
    assert "max_output_tokens" not in captured["json"] and "temperature" not in captured["json"]
    assert all(message["role"] != "system" for message in captured["json"]["input"])
    events.pop()
    with pytest.raises(ProviderError, match="terputus"):
        chatgpt_plan.generate(connection_id, request)
    with pytest.raises(ProviderError, match="Model"):
        chatgpt_plan.generate(
            connection_id, GenerationRequest(model_id="unknown", messages=request.messages)
        )


def test_account_model_isolation_and_cloud_permission(client, vault, monkeypatch):
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    first, second = "c" * 32, "d" * 32
    for cid, model in [(first, "model-a"), (second, "model-b")]:
        chatgpt_plan.save_profile(cid, profile(model_ids=[model]))
        db.add(
            AIProviderConnection(
                id=cid,
                owner_id="local",
                provider="chatgpt",
                connection_type="chatgpt",
                label=cid,
                connection_status="connected",
            )
        )
        db.add(
            AIModelCatalog(provider="chatgpt", model_id=model, display_name=model, capabilities={})
        )
    db.commit()
    rows = client.get("/api/v1/ai/models").json()
    assert {(r["connection_id"], r["model_id"]) for r in rows if r["provider"] == "chatgpt"} == {
        (first, "model-a"),
        (second, "model-b"),
    }
    assert (
        client.patch(
            "/api/v1/ai/preferences",
            json={"default_connection_id": first, "default_model_id": "model-b"},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/v1/ai/preferences",
            json={"default_connection_id": first, "default_model_id": "model-a"},
        ).status_code
        == 200
    )
    payload = {"messages": [{"role": "user", "content": "hello"}]}
    assert client.post("/api/v1/ai/generate", json=payload).status_code == 403
    client.patch("/api/v1/ai/preferences", json={"cloud_allowed": True}).raise_for_status()
    assert client.post("/api/v1/ai/generate", json=payload).status_code == 428
    monkeypatch.setattr(
        chatgpt_plan,
        "generate",
        lambda cid, request: GenerationResult("hasil", "chatgpt", request.model_id),
    )
    response = client.post(
        "/api/v1/ai/generate", json={**payload, "confirm_cloud_data_transfer": True}
    )
    assert response.status_code == 200 and response.json()["content"] == "hasil"
    assert response.json()["credential_source"] == "chatgpt"
    generator.close()


def test_signout_clears_tokens_even_when_remote_revocation_fails(vault, monkeypatch):
    connection_id = "e" * 32
    chatgpt_plan.save_profile(connection_id, profile())
    monkeypatch.setattr(chatgpt_plan, "revoke_profile", lambda p: False)
    assert chatgpt_plan.sign_out(connection_id) is False
    saved = chatgpt_plan.load_profile(connection_id)
    assert saved["client_id"] == "client-a" and saved["subject"] == "user-a"
    assert all(k not in saved for k in ("access_token", "refresh_token", "id_token"))
    with pytest.raises(ProviderError):
        chatgpt_plan.access_token(connection_id)


def test_reject_non_local_requests():
    with pytest.raises(ProviderError):
        chatgpt_signin.require_local(
            SimpleNamespace(
                client=SimpleNamespace(host="10.0.0.2"), headers={"host": "127.0.0.1:8000"}
            )
        )
    with pytest.raises(ProviderError):
        chatgpt_signin.require_local(
            SimpleNamespace(
                client=SimpleNamespace(host="127.0.0.1"), headers={"host": "evil.example"}
            )
        )
    chatgpt_signin.require_local(
        SimpleNamespace(
            client=SimpleNamespace(host="127.0.0.1"),
            headers={"host": "127.0.0.1:8000", "origin": "http://localhost:5173"},
        )
    )


def test_cancel_login_and_reject_invalid_callback(vault, monkeypatch):
    calls = []
    monkeypatch.setattr(chatgpt_signin, "exchange", lambda *args: calls.append(args))
    item = chatgpt_signin.start()
    params = parse_qs(urlparse(item["authorize_url"]).query)
    assert params["client_id"] == ["dynamic_agent_client"]
    assert params["code_challenge_method"] == ["S256"]
    assert "chatgpt.tokens.use.direct" in params["scope"][0]
    assert chatgpt_signin.cancel(item["attempt_id"]) is True
    assert chatgpt_signin.cancel(item["attempt_id"]) is False
    assert chatgpt_signin.status(item["attempt_id"])["status"] == "cancelled"
    assert calls == []


def test_expired_session_fails_without_losing_saved_profile(vault, monkeypatch):
    connection_id = "f" * 32
    chatgpt_plan.save_profile(connection_id, profile(expires_at=0))

    def failure(payload):
        raise ProviderError("Sesi ChatGPT tidak dapat diperbarui. Hubungkan kembali akun.")

    monkeypatch.setattr(chatgpt_plan, "_token_request", failure)
    with pytest.raises(ProviderError, match="Hubungkan kembali"):
        chatgpt_plan.access_token(connection_id)
    assert chatgpt_plan.load_profile(connection_id)["client_id"] == "client-a"


def test_signout_api_warns_when_remote_revoke_not_confirmed(client, vault, monkeypatch):
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    connection_id = "1" * 32
    chatgpt_plan.save_profile(connection_id, profile())
    db.add(
        AIProviderConnection(
            id=connection_id,
            owner_id="local",
            provider="chatgpt",
            connection_type="chatgpt",
            label="ChatGPT",
            connection_status="connected",
        )
    )
    db.add(
        AIModelCatalog(
            provider="chatgpt", model_id="model-a", display_name="Model A", capabilities={}
        )
    )
    db.commit()
    monkeypatch.setattr(chatgpt_signin, "require_local", lambda request: None)
    monkeypatch.setattr(chatgpt_plan, "revoke_profile", lambda credentials: False)
    client.patch(
        "/api/v1/ai/preferences",
        json={"default_connection_id": connection_id, "default_model_id": "model-a"},
    ).raise_for_status()
    client.put(
        "/api/v1/ai/assignments/discovery",
        json={
            "selection_strategy": "pinned",
            "provider_connection_id": connection_id,
            "model_id": "model-a",
        },
    ).raise_for_status()
    listed = client.get("/api/v1/ai/connections")
    assert "access-secret" not in listed.text and "refresh-secret" not in listed.text
    assert client.delete("/api/v1/ai/connections/" + connection_id).status_code == 409
    result = client.post("/api/v1/ai/chatgpt/connections/" + connection_id + "/signout")
    assert result.status_code == 200 and result.json()["revoked"] is False
    assert client.get("/api/v1/ai/connections").json()[0]["connection_status"] == "signed_out"
    assert client.get("/api/v1/ai/preferences").json()["default_connection_id"] is None
    assert client.get("/api/v1/ai/assignments").json()[0]["selection_strategy"] == "inherit"
    assert "refresh_token" not in chatgpt_plan.load_profile(connection_id)
    assert client.delete("/api/v1/ai/connections/" + connection_id).status_code == 204
    generator.close()


def test_invalid_authorized_party_rejected(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        chatgpt_signin.jwt,
        "PyJWKClient",
        lambda *a, **kw: SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=key.public_key())
        ),
    )
    claims = {
        "iss": "https://auth.openai.com",
        "aud": ["client-a", "other"],
        "azp": "other",
        "sub": "user-a",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "nonce": "expected",
    }
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})
    with pytest.raises(ProviderError):
        chatgpt_signin.validate_identity(token, "client-a", "expected")


def test_model_catalog_is_account_scoped_and_deduplicated(vault, monkeypatch):
    connection_id = "2" * 32
    chatgpt_plan.save_profile(connection_id, profile())
    payload = {
        "models": [
            {"slug": "first", "display_name": "First", "visibility": "list"},
            {"slug": "first", "visibility": "list"},
            {"slug": "private", "visibility": "hidden"},
            {"slug": "", "visibility": "list"},
        ]
    }
    monkeypatch.setattr(
        chatgpt_plan.httpx,
        "get",
        lambda *a, **kw: SimpleNamespace(is_success=True, json=lambda: payload),
    )
    models = chatgpt_plan.list_models(connection_id)
    assert [m.model_id for m in models] == ["first"]
    assert chatgpt_plan.load_profile(connection_id)["model_ids"] == ["first"]


def test_quota_error_offers_usage_guidance(vault, monkeypatch):
    connection_id = "3" * 32
    chatgpt_plan.save_profile(connection_id, profile())

    class Stream:
        is_success = False
        status_code = 429

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(chatgpt_plan.httpx, "stream", lambda *args, **kwargs: Stream())
    with pytest.raises(ProviderError, match="Settings → Usage") as result:
        chatgpt_plan.generate(
            connection_id,
            GenerationRequest(
                model_id="model-a", messages=[AIMessage(role="user", content="hello")]
            ),
        )
    assert result.value.retryable


def test_reconnect_reuses_client_without_new_registration(vault):
    connection_id = "4" * 32
    chatgpt_plan.save_profile(connection_id, profile())
    attempt = chatgpt_signin.start(connection_id)
    params = parse_qs(urlparse(attempt["authorize_url"]).query)
    assert params["client_id"] == ["client-a"]
    assert "agent_name_hint" not in params
    assert params["login_hint"] == ["a@example.test"]
    assert chatgpt_signin.cancel(attempt["attempt_id"])


def test_model_fetch_does_not_restore_a_logged_out_session(vault, monkeypatch):
    connection_id = "5" * 32
    chatgpt_plan.save_profile(connection_id, profile())
    monkeypatch.setattr(chatgpt_plan, "revoke_profile", lambda credentials: True)

    def get_models(*args, **kwargs):
        assert chatgpt_plan.sign_out(connection_id)
        return SimpleNamespace(
            is_success=True, json=lambda: {"models": [{"slug": "model-a", "visibility": "list"}]}
        )

    monkeypatch.setattr(chatgpt_plan.httpx, "get", get_models)
    with pytest.raises(ProviderError, match="Sesi ChatGPT berubah"):
        chatgpt_plan.list_models(connection_id)
    assert "model_ids" not in chatgpt_plan.load_profile(connection_id)


def test_late_model_test_does_not_mark_signed_out_account_connected(client, vault, monkeypatch):
    from backend.app.ai.domain import ModelInfo

    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    cid = "6" * 32
    db.add(
        AIProviderConnection(
            id=cid,
            owner_id="local",
            provider="chatgpt",
            connection_type="chatgpt",
            label="Account",
            connection_status="connected",
        )
    )
    db.commit()
    chatgpt_plan.save_profile(cid, profile())

    def fake_list(connection_id):
        with sessionmaker(bind=db.get_bind(), expire_on_commit=False)() as other:
            row = other.get(AIProviderConnection, connection_id)
            row.connection_status = "signed_out"
            other.commit()
        return [ModelInfo("model-a", "Model A")]

    monkeypatch.setattr(chatgpt_plan, "list_models", fake_list)
    response = client.post("/api/v1/ai/connections/" + cid + "/test")
    assert response.status_code == 409
    db.expire_all()
    assert db.get(AIProviderConnection, cid).connection_status == "signed_out"
    generator.close()


def test_failed_identity_validation_revokes_newly_issued_session(monkeypatch):
    body = {
        "id_token": "id",
        "access_token": "access",
        "refresh_token": "new-refresh",
        "token_type": "Bearer",
        "expires_in": 3600,
        "scope": "openid resource.invoke chatgpt.tokens.use.direct",
    }
    monkeypatch.setattr(
        chatgpt_signin.httpx,
        "post",
        lambda *a, **kw: SimpleNamespace(is_success=True, json=lambda: body),
    )
    monkeypatch.setattr(
        chatgpt_signin,
        "validate_identity",
        lambda *args: {"sub": "unexpected", "iss": "https://auth.openai.com"},
    )
    called = []
    monkeypatch.setattr(chatgpt_plan, "revoke_profile", lambda p: called.append(p) or False)
    with pytest.raises(ProviderError, match="Pencabutan sesi belum terkonfirmasi"):
        chatgpt_signin.exchange(
            "code",
            "client-a",
            "verifier",
            "http://127.0.0.1:1/auth/callback",
            "nonce",
            {"subject": "expected", "issuer": "https://auth.openai.com"},
        )
    assert called == [{"refresh_token": "new-refresh", "client_id": "client-a"}]


def test_signout_and_delete_block_while_reconnect_is_pending(client, vault, monkeypatch):
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    cid = "7" * 32
    chatgpt_plan.save_profile(cid, profile())
    row = AIProviderConnection(
        id=cid,
        owner_id="local",
        provider="chatgpt",
        connection_type="chatgpt",
        label="Account",
        connection_status="connected",
    )
    db.add(row)
    db.commit()
    monkeypatch.setattr(chatgpt_signin, "require_local", lambda request: None)
    monkeypatch.setattr(chatgpt_plan, "revoke_profile", lambda p: True)
    attempt = chatgpt_signin.start(cid)
    result = client.post("/api/v1/ai/chatgpt/connections/" + cid + "/signout")
    assert result.status_code == 409
    assert chatgpt_signin.cancel(attempt["attempt_id"])
    assert client.post("/api/v1/ai/chatgpt/connections/" + cid + "/signout").status_code == 200
    attempt = chatgpt_signin.start(cid)
    assert client.delete("/api/v1/ai/connections/" + cid).status_code == 409
    assert chatgpt_signin.cancel(attempt["attempt_id"])
    assert client.delete("/api/v1/ai/connections/" + cid).status_code == 204
    generator.close()
