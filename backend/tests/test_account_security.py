from backend.app.services.account_security import hash_password, verify_password, new_session_token, session_token_hash


def test_password_hashes_use_random_salts_and_verify():
    password = "password pengguna yang panjang"
    first = hash_password(password)
    second = hash_password(password)
    assert first != second
    assert password not in first
    assert verify_password(password, first)
    assert not verify_password("password salah", first)
    assert not verify_password(password, "scrypt$malformed")


def test_session_tokens_are_unique_and_not_stored_verbatim():
    a, b = new_session_token(), new_session_token()
    assert a != b
    assert session_token_hash(a) != a
    assert session_token_hash(a) != session_token_hash(b)


def test_account_sessions_expire_and_logout():
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from backend.app.core.database import Base
    from backend.app.models.account import AccountSession
    from backend.app.services.accounts import create_account, authenticate, issue_session, get_session_account, revoke_session
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        user = create_account(db, "Test@example.org", "Nama", "kata sandi yang panjang")
        assert authenticate(db, "test@example.org", "kata sandi yang panjang").id == user.id
        assert authenticate(db, "test@example.org", "salah") is None
        token = issue_session(db, user)
        assert get_session_account(db, token).id == user.id
        db.get(AccountSession, session_token_hash(token)).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
        assert get_session_account(db, token) is None
        revoke_session(db, token)
        assert db.get(AccountSession, session_token_hash(token)) is None
    engine.dispose()


def test_register_login_session_logout(client, monkeypatch):
    monkeypatch.setenv("AVYRA_COOKIE_SECURE", "false")
    path = "/api/v1/account"
    registered = client.post(path + "/register", json={"email":"mahasiswa@example.org", "name":"Mahasiswa", "password":"kata sandi yang aman"})
    assert registered.status_code == 201
    assert "httponly" in registered.headers["set-cookie"].lower()
    assert client.get(path + "/me").json()["email"] == "mahasiswa@example.org"
    assert client.post(path + "/logout").status_code == 200
    assert client.get(path + "/me").status_code == 401
    assert client.post(path + "/login", json={"email":"mahasiswa@example.org", "password":"salah"}).status_code == 401
    assert client.post(path + "/login", json={"email":"mahasiswa@example.org", "password":"kata sandi yang aman"}).status_code == 200


def test_short_password_registration_and_login(client, monkeypatch):
    monkeypatch.setenv("AVYRA_COOKIE_SECURE", "false")
    path = "/api/v1/account"
    payload = {"email": "short@example.org", "name": "Mahasiswa", "password": "abc"}
    assert client.post(path + "/register", json={**payload, "password": ""}).status_code == 422
    assert client.post(path + "/register", json=payload).status_code == 201
    assert client.post(path + "/logout").status_code == 200
    assert client.post(path + "/login", json={"email": payload["email"], "password": "abc"}).status_code == 200


def test_multiuser_project_and_ai_isolation(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from backend.app.core.database import Base, get_db
    import backend.app.core.database as database
    from backend.app.main import app
    engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)
    def get_test_db():
        with sessions() as db:
            yield db
    app.dependency_overrides[get_db] = get_test_db
    monkeypatch.setattr(database, "SessionLocal", sessions)
    monkeypatch.setenv("AVYRA_MULTIUSER", "true")
    monkeypatch.setenv("AVYRA_COOKIE_SECURE", "false")
    try:
        with TestClient(app) as a, TestClient(app) as b:
            unauthorized = a.get("/api/v1/projects", headers={"origin":"http://localhost:5173"})
            assert unauthorized.status_code == 401
            assert unauthorized.headers["access-control-allow-origin"] == "http://localhost:5173"
            assert unauthorized.headers["access-control-allow-credentials"] == "true"
            for client, email in [(a,"a@example.org"), (b,"b@example.org")]:
                assert client.post("/api/v1/account/register", json={"email":email,"name":"Mahasiswa","password":"kata sandi yang panjang"}).status_code == 201
            assert a.get("/api/v1/account/me").status_code == 200
            created=a.post("/api/v1/projects",json={})
            assert created.status_code == 201, created.text
            pid=created.json()["id"]
            assert len(a.get("/api/v1/projects").json()) == 1
            assert b.get("/api/v1/projects").json() == []
            assert b.get("/api/v1/projects/"+pid).status_code == 404
            assert b.get("/api/v1/projects/"+pid+"/discovery").status_code == 404
            assert b.post("/api/v1/ai/generate",json={"project_id":pid,"messages":[{"role":"user","content":"tes"}]}).status_code == 404
            from backend.app.models.ai_gateway import AIProviderConnection
            with sessions() as db:
                user_id = a.get("/api/v1/account/me").json()["id"]
                record = AIProviderConnection(owner_id=user_id, provider="openai", connection_type="byok", label="Milik A")
                db.add(record)
                db.commit()
                connection_id = record.id
            connection = a.get("/api/v1/ai/connections")
            assert connection.status_code == 200, connection.text
            assert connection.json()[0]["id"] == connection_id
            assert b.get("/api/v1/ai/connections").json() == []
            assert b.delete("/api/v1/ai/connections/"+connection_id).status_code == 404
            assert a.patch("/api/v1/ai/preferences", json={"cloud_allowed":True}).status_code == 200
            assert b.get("/api/v1/ai/preferences").json()["cloud_allowed"] is False
            assert a.post("/api/v1/projects", json={}, headers={"origin":"https://evil.example"}).status_code == 403
            assert a.post("/api/v1/account/logout").status_code == 200
            assert a.get("/api/v1/projects").status_code == 401
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
