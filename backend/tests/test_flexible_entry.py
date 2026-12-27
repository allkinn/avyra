"""Independent entry points and explicitly accepted Discovery suggestions."""


def test_flexible_entry_and_reviewed_literature_suggestion(client, monkeypatch):
    from backend.app.api.v1.routes import proposal
    project = client.post("/api/v1/projects", json={}).json()
    root = "/api/v1/projects/" + project["id"]
    assert client.get(root + "/literature").status_code == 200
    assert client.get(root + "/discussion").status_code == 200
    draft = client.get(root + "/proposal").json()
    assert client.get(root).json()["current_stage"] == "discovery"
    assert client.get(root + "/discovery/suggestions").json() == []
    monkeypatch.setattr(proposal, "search_crossref", lambda *_: [{"doi":"10.1234/example", "title":"Solar microgrid control", "authors":"A", "year":2024, "venue":"Journal"}])
    assert client.post(root + "/proposal/search", json={"query":"solar microgrid", "version":draft["version"]}).status_code == 200
    selected = client.put(root + "/proposal/sources", json={"dois":["10.1234/example"], "version":1})
    assert selected.status_code == 200
    options = client.get(root + "/discovery/suggestions").json()
    assert len(options) == 1 and options[0]["source"] == "literature"
    assert client.get(root + "/discovery").json()["student_context"] == {}
    choice = {"source":options[0]["source"], "value":options[0]["value"]}
    result = client.post(root + "/discovery/suggestions/apply", json=choice)
    assert result.status_code == 200
    assert result.json()["student_context"]["interests"] == choice["value"]
    assert result.json()["current_field"] == "skills"
    assert client.post(root + "/discovery/suggestions/apply", json=choice).status_code == 409
    assert client.get(root + "/discovery/suggestions").json() == []
    sections = {"bab1":"Draf mandiri", "bab2":"", "bab3":""}
    assert client.put(root + "/proposal", json={"version":2, "sections":sections}).status_code == 200
    assert client.get(root + "/proposal").json()["sections"] == sections


def test_discussion_suggestion_is_proposed_not_written(client):
    from backend.app.core.database import get_db
    from backend.app.main import app
    from backend.app.models.discussion import Discussion
    project = client.post("/api/v1/projects", json={}).json()
    root = "/api/v1/projects/" + project["id"]
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    db.add(Discussion(project_id=project["id"], version=1, profile={}, turns=[], plan={}, approvals=[{"version":1,"summary":"Evaluasi pengendalian microgrid surya dalam kondisi gangguan sensor.","keywords":"solar microgrid"}]))
    db.commit()
    db_generator.close()
    options = client.get(root + "/discovery/suggestions").json()
    assert len(options) == 1 and options[0]["source"] == "discussion"
    assert client.get(root + "/discovery").json()["student_context"] == {}
    assert client.post(root + "/discovery/suggestions/apply", json=options[0]).status_code == 200
    assert client.get(root + "/literature").json()["direction"]["keywords"] == "solar microgrid"


def test_ai_profile_suggestions_must_quote_user_and_be_approved(client, monkeypatch):
    from backend.app.api.v1.routes import discovery
    from backend.app.core.database import get_db
    from backend.app.main import app
    from backend.app.models.discussion import Discussion
    project = client.post("/api/v1/projects", json={}).json()
    root = "/api/v1/projects/" + project["id"]
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    db.add(Discussion(project_id=project["id"], version=1, profile={}, turns=[{"text":"Saya bisa Python dan punya multimeter.", "reply":"Bagus"}], plan={}, approvals=[]))
    db.commit()
    db_generator.close()
    monkeypatch.setattr(discovery, "generate_text", lambda *_: {"content": '{"suggestions":[{"field":"skills","quote":"Saya bisa Python"},{"field":"budget","quote":"Rp 50 juta"}]}'} )
    result = client.post(root + "/discovery/suggestions/from-discussion", json={})
    assert result.status_code == 200
    assert result.json() == [{"field":"skills", "source":"discussion_quote", "value":"Saya bisa Python"}]
    assert client.get(root + "/discovery").json()["student_context"] == {}
    assert client.post(root + "/discovery/suggestions/apply", json={"field":"budget", "source":"discussion_quote", "value":"Rp 50 juta"}).status_code == 409
    response = client.post(root + "/discovery/suggestions/apply", json=result.json()[0])
    assert response.status_code == 200
    assert response.json()["student_context"] == {"skills":"Saya bisa Python"}
    assert response.json()["current_field"] == "interests"


def test_discuss_and_generate_before_discovery(client, monkeypatch):
    import json
    from backend.app.api.v1.routes import discussion, proposal
    from backend.tests.test_discussion import PLAN
    project = client.post("/api/v1/projects", json={}).json()
    root = "/api/v1/projects/" + project["id"]
    monkeypatch.setattr(discussion, "generate_text", lambda *_: {"content":json.dumps(PLAN)})
    result = client.post(root + "/discussion/messages", json={"version":0,"text":"Saya ingin membuat pengukuran sensor suhu."})
    assert result.status_code == 200
    assert client.get(root + "/discussion").json()["turns"][0]["text"] == "Saya ingin membuat pengukuran sensor suhu."
    assert client.get(root).json()["current_stage"] == "discovery"
    monkeypatch.setattr(proposal, "search_crossref", lambda *_: [{"doi":"10.1234/example", "title":"Sensor suhu", "authors":"A", "year":2024, "venue":"Journal"}])
    client.post(root + "/proposal/search", json={"query":"temperature sensor", "version":0}).raise_for_status()
    client.put(root + "/proposal/sources", json={"dois":["10.1234/example"], "version":1}).raise_for_status()
    assert client.post(root + "/proposal/generate", json={"version":2}).status_code == 422
    client.patch(root, json={"topic_brief":"Analisis akurasi sensor suhu."}).raise_for_status()
    monkeypatch.setattr(proposal, "generate_text", lambda *_: {"content":json.dumps({"bab1":"Awal [S1]","bab2":"Teori","bab3":"Metode"})})
    result = client.post(root + "/proposal/generate", json={"version":2})
    assert result.status_code == 200
    assert result.json()["sections"]["bab1"] == "Awal [S1]"
    assert client.get(root).json()["current_stage"] == "discovery"
