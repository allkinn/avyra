"""Invitation, isolation, quota and sponsor regression tests. No live model calls."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.domain import GenerationResult, ProviderError
from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.services import closed_beta

PREFIX = "/api/v1"
INVITES = {"a@example.org": "test-only-invite-a", "b@example.org": "test-only-invite-b"}


def hashes(invites):
    return json.dumps({email: hashlib.sha256(code.encode()).hexdigest() for email, code in invites.items()})


@pytest.fixture()
def beta(monkeypatch):
    import backend.app.core.database as database
    from backend.app.api.v1.routes import accounts
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)
    def get_test_db():
        with sessions() as db:
            yield db
    app.dependency_overrides[get_db] = get_test_db
    monkeypatch.setattr(database, "SessionLocal", sessions)
    monkeypatch.setattr(accounts, "_attempts", {})
    monkeypatch.setenv("AVYRA_MULTIUSER", "true")
    monkeypatch.setenv("AVYRA_COOKIE_SECURE", "false")
    monkeypatch.setenv("AVYRA_CLOSED_BETA", "true")
    monkeypatch.setenv("AVYRA_BETA_INVITES", hashes(INVITES))
    monkeypatch.setenv("AVYRA_BETA_API_KEY", "fake-sponsor-key-for-tests")
    monkeypatch.setenv("AVYRA_BETA_GEMINI_MODEL", "gemini-test")
    monkeypatch.setenv("AVYRA_BETA_DAILY_REQUEST_LIMIT", "1")
    monkeypatch.setenv("AVYRA_BETA_TOTAL_REQUEST_LIMIT", "2")
    monkeypatch.setenv("AVYRA_BETA_MAX_INPUT_BYTES", "100")
    monkeypatch.setenv("AVYRA_BETA_MAX_OUTPUT_TOKENS", "100")
    try:
        with TestClient(app) as a, TestClient(app) as b:
            yield a, b
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def register(client, email, code):
    return client.post(PREFIX + "/account/register", json={
        "email": email, "name": "Tester", "password": "sandi beta panjang", "invite_code": code,
    })


def test_invite_required_and_removed_email_revokes_session(beta, monkeypatch):
    a, b = beta
    assert a.get(PREFIX + "/account/beta-status").json() == {"enabled": True}
    assert register(a, "outsider@example.org", "no-code").status_code == 403
    assert register(a, "a@example.org", INVITES["b@example.org"]).status_code == 403
    assert register(a, "A@example.org", INVITES["a@example.org"]).status_code == 201
    assert register(b, "a@example.org", INVITES["a@example.org"]).status_code != 201
    assert register(b, "b@example.org", INVITES["b@example.org"]).status_code == 201
    p = a.post(PREFIX + "/projects", json={})
    assert p.status_code == 201
    assert b.get(PREFIX + "/projects/" + p.json()["id"]).status_code == 404
    monkeypatch.setenv("AVYRA_BETA_INVITES", hashes({"b@example.org": INVITES["b@example.org"]}))
    assert a.get(PREFIX + "/account/me").status_code == 401
    assert a.get(PREFIX + "/projects").status_code == 401
    assert a.post(PREFIX + "/account/login", json={"email":"a@example.org","password":"sandi beta panjang"}).status_code == 401


def test_bad_config_fails_closed(beta, monkeypatch):
    a, _ = beta
    monkeypatch.setenv("AVYRA_BETA_INVITES", hashes({f"u{i}@example.org": "invite" for i in range(6)}))
    assert register(a, "u0@example.org", "invite").status_code == 403
    monkeypatch.setenv("AVYRA_MULTIUSER", "false")
    assert a.get(PREFIX + "/projects").status_code == 503


def test_public_beta_allows_signup_and_keeps_projects_private(beta, monkeypatch):
    monkeypatch.setenv("AVYRA_PUBLIC_BETA", "true")
    a, b = beta
    assert a.get(PREFIX + "/account/beta-status").json() == {"enabled": False}
    assert register(a, "new-one@example.org", None).status_code == 201
    assert register(b, "new-two@example.org", None).status_code == 201
    project = a.post(PREFIX + "/projects", json={})
    assert project.status_code == 201
    assert b.get(PREFIX + "/projects/" + project.json()["id"]).status_code == 404
    assert a.post(PREFIX + "/account/logout").status_code == 200
    assert a.post(PREFIX + "/account/login", json={"email": "new-one@example.org", "password": "sandi beta panjang"}).status_code == 200


def test_sponsor_opt_in_fixed_model_and_attempt_limits(beta, monkeypatch):
    from backend.app.api.v1.routes import ai
    a, b = beta
    for c, email in [(a, "a@example.org"), (b, "b@example.org")]:
        assert register(c, email, INVITES[email]).status_code == 201
    calls = []
    def fake_generate(db, *, request, connection):
        from backend.app.ai.credentials import resolve_api_key
        assert request.model_id == "gemini-test"
        assert connection.provider == "gemini" and connection.connection_type == "beta"
        assert resolve_api_key(connection) == "fake-sponsor-key-for-tests"
        calls.append(request)
        if len(calls) == 2:
            raise ProviderError("Provider tidak tersedia.")
        return GenerationResult("jawaban", "gemini", "gemini-test", 10, 5)
    monkeypatch.setattr(ai, "gateway_generate", fake_generate)
    req = {"messages":[{"role":"user","content":"uji AI"}],"max_output_tokens":50}
    assert a.post(PREFIX + "/ai/generate", json=req).status_code == 403
    for c in (a, b):
        assert c.patch(PREFIX + "/ai/preferences", json={"cloud_allowed":True}).status_code == 200
    assert a.post(PREFIX + "/ai/generate", json=req).status_code == 428
    req["confirm_cloud_data_transfer"] = True
    assert a.post(PREFIX + "/ai/generate", json={**req,"model_id":"other"}).status_code == 409
    assert a.post(PREFIX + "/ai/generate", json={**req,"max_output_tokens":101}).status_code == 422
    assert a.post(PREFIX + "/ai/generate", json={**req,"messages":[{"role":"user","content":"x"*101}]}).status_code == 422
    result=a.post(PREFIX + "/ai/generate", json=req)
    assert result.status_code == 200, result.text
    assert result.json()["credential_source"] == "beta"
    assert "fake-sponsor-key" not in result.text
    assert a.get(PREFIX + "/ai/beta-quota").json()["daily_remaining"] == 0
    assert a.post(PREFIX + "/ai/generate", json=req).status_code == 429
    assert b.post(PREFIX + "/ai/generate", json=req).status_code == 502
    assert b.get(PREFIX + "/ai/beta-quota").json()["total_remaining"] == 0
    assert b.post(PREFIX + "/ai/generate", json=req).status_code == 429
    assert len(calls) == 2
    assert a.get(PREFIX + "/ai/connections").json() == []
    assert a.post(PREFIX + "/ai/connections", json={"provider":"gemini","connection_type":"managed"}).status_code == 403
    monkeypatch.delenv("AVYRA_BETA_API_KEY")
    assert a.get(PREFIX + "/ai/beta-quota").json()["sponsored_model"] is None


def test_concurrent_reservations_cannot_exceed_global_cap(tmp_path, monkeypatch):
    monkeypatch.setenv("AVYRA_CLOSED_BETA", "true")
    monkeypatch.setenv("AVYRA_BETA_API_KEY", "test-only")
    monkeypatch.setenv("AVYRA_BETA_GEMINI_MODEL", "gemini-test")
    monkeypatch.setenv("AVYRA_BETA_DAILY_REQUEST_LIMIT", "2")
    monkeypatch.setenv("AVYRA_BETA_TOTAL_REQUEST_LIMIT", "3")
    engine=create_engine(f"sqlite:///{tmp_path / 'counters.db'}", connect_args={"timeout":15})
    Base.metadata.create_all(engine)
    def attempt(i):
        with Session(engine) as db:
            try:
                closed_beta.reserve(db, f"tester-{i % 2}", 10, 10)
                return True
            except HTTPException as exc:
                assert exc.status_code == 429
                return False
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(attempt, range(10)))
        assert sum(results) == 3
        with Session(engine) as db:
            assert closed_beta.remaining(db, "tester-0")["total_remaining"] == 0
    finally:
        engine.dispose()
