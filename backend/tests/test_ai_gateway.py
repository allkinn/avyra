from __future__ import annotations

import base64
import secrets

from fastapi.testclient import TestClient

from backend.app.ai.crypto import decrypt_secret, encrypt_secret


def test_provider_registry_lists_supported_providers(client: TestClient):
    response = client.get("/api/v1/ai/providers")
    assert response.status_code == 200
    assert {item["provider"] for item in response.json()} == {
        "openai", "anthropic", "gemini", "deepseek", "ollama"
    }


def test_preferences_are_safe_by_default(client: TestClient):
    response = client.get("/api/v1/ai/preferences")
    assert response.status_code == 200
    prefs = response.json()
    assert prefs["mode"] == "simple"
    assert prefs["performance_mode"] == "auto"
    assert prefs["cloud_allowed"] is False
    assert prefs["ask_before_cloud"] is True


def test_master_key_encryption_round_trip(monkeypatch):
    key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
    monkeypatch.setenv("AVYRA_CREDENTIALS_MASTER_KEY", key)
    encrypted, version = encrypt_secret("test-provider-secret")
    assert "test-provider-secret" not in encrypted
    assert decrypt_secret(encrypted, version) == "test-provider-secret"


def test_byok_connection_is_encrypted_and_never_returned(client: TestClient, monkeypatch):
    master_key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
    monkeypatch.setenv("AVYRA_CREDENTIALS_MASTER_KEY", master_key)
    api_key = "sk-test-credential-do-not-return"
    response = client.post(
        "/api/v1/ai/connections",
        json={"provider": "openai", "connection_type": "byok", "api_key": api_key},
    )
    assert response.status_code == 201
    assert api_key not in response.text
    assert "encrypted_secret" not in response.text
    listed = client.get("/api/v1/ai/connections")
    assert listed.status_code == 200
    assert api_key not in listed.text
    assert "encrypted_secret" not in listed.text


def test_byok_requires_master_key(client: TestClient, monkeypatch):
    monkeypatch.delenv("AVYRA_CREDENTIALS_MASTER_KEY", raising=False)
    response = client.post(
        "/api/v1/ai/connections",
        json={"provider": "anthropic", "connection_type": "byok", "api_key": "sk-ant-test-key"},
    )
    assert response.status_code == 503
    assert "AVYRA_CREDENTIALS_MASTER_KEY" in response.json()["detail"]


def test_managed_connection_uses_backend_environment_key(client: TestClient, monkeypatch):
    monkeypatch.setenv("AVYRA_OPENAI_API_KEY", "operator-managed-test-key")
    response = client.post(
        "/api/v1/ai/connections",
        json={"provider": "openai", "connection_type": "managed"},
    )
    assert response.status_code == 201
    assert "operator-managed-test-key" not in response.text
    assert response.json()["connection_type"] == "managed"


def test_local_ollama_rejects_remote_endpoint(client: TestClient):
    response = client.post(
        "/api/v1/ai/connections",
        json={
            "provider": "ollama",
            "connection_type": "local",
            "base_url": "http://example.com:11434",
        },
    )
    assert response.status_code == 422


def test_local_ollama_accepts_loopback_endpoint(client: TestClient):
    response = client.post(
        "/api/v1/ai/connections",
        json={
            "provider": "ollama",
            "connection_type": "local",
            "base_url": "http://127.0.0.1:11434",
        },
    )
    assert response.status_code == 201
    assert response.json()["base_url"] == "http://127.0.0.1:11434"


def test_cloud_generation_requires_opt_in_and_per_request_confirmation(
    client: TestClient, monkeypatch
):
    monkeypatch.setenv("AVYRA_OPENAI_API_KEY", "operator-managed-test-key")
    connection = client.post(
        "/api/v1/ai/connections",
        json={"provider": "openai", "connection_type": "managed"},
    )
    assert connection.status_code == 201
    request = {
        "agent_key": "manual",
        "connection_id": connection.json()["id"],
        "model_id": "example-model",
        "messages": [{"role": "user", "content": "Hello"}],
    }
    assert client.post("/api/v1/ai/generate", json=request).status_code == 403

    enabled = client.patch("/api/v1/ai/preferences", json={"cloud_allowed": True})
    assert enabled.status_code == 200
    assert client.post("/api/v1/ai/generate", json=request).status_code == 428

    request["confirm_cloud_data_transfer"] = True
    assert client.post("/api/v1/ai/generate", json=request).status_code == 502


def test_local_only_prevents_cloud_connection(client: TestClient, monkeypatch):
    monkeypatch.setenv("AVYRA_OPENAI_API_KEY", "operator-managed-test-key")
    connection = client.post(
        "/api/v1/ai/connections",
        json={"provider": "openai", "connection_type": "managed"},
    )
    assert connection.status_code == 201
    client.patch(
        "/api/v1/ai/preferences",
        json={"performance_mode": "local", "cloud_allowed": True},
    )
    response = client.post(
        "/api/v1/ai/generate",
        json={
            "connection_id": connection.json()["id"],
            "model_id": "example-model",
            "messages": [{"role": "user", "content": "Hello"}],
            "confirm_cloud_data_transfer": True,
        },
    )
    assert response.status_code == 403
    assert client.get("/api/v1/ai/preferences").json()["cloud_allowed"] is False


def test_assignment_requires_discovered_model(client: TestClient, monkeypatch):
    monkeypatch.setenv("AVYRA_OPENAI_API_KEY", "operator-managed-test-key")
    connection = client.post(
        "/api/v1/ai/connections",
        json={"provider": "openai", "connection_type": "managed"},
    ).json()
    response = client.put(
        "/api/v1/ai/assignments/discovery",
        json={
            "selection_strategy": "pinned",
            "provider_connection_id": connection["id"],
            "model_id": "unknown-model",
        },
    )
    assert response.status_code == 422
