import json

from backend.app.api.v1.routes import discussion, literature, proposal
from backend.tests.test_guided_workflow import complete_discovery, create_project

PLAN = {
    "reply": "Periksa batas biaya dan metode uji.",
    "problem": "Galat pembacaan sensor", "goal": "Rancang alat ukur suhu",
    "method": "Rekam suhu referensi", "validation": "Bandingkan galat absolut",
    "feasibility": "Laboratorium tersedia dan biaya sesuai",
    "ready": True, "understood": True,
    "summary": "Mengukur galat sensor suhu di laboratorium menggunakan termometer pembanding.",
    "keywords": "temperature sensor calibration",
}


def start(client):
    pid = create_project(client)["id"]
    root = "/api/v1/projects/" + pid
    assert client.get(root + "/discussion").status_code == 409
    complete_discovery(client, pid)
    return root


def test_coaching_consent_pivot_and_first_draft(client, monkeypatch):
    root = start(client)
    chat, lit = root + "/discussion", root + "/literature"
    assert client.post(chat + "/messages", json={"version": 0, "text": "wleee"}).status_code == 422
    doc = client.post(chat + "/document?filename=ide.txt", content=b"Rangkaian sensor suhu").json()
    assert doc["text"] == "Rangkaian sensor suhu"
    prompts = []

    def mentor(req, db):
        assert req.agent_key == "topic_research"
        prompts.append(json.loads(req.messages[0].content))
        return {"content": json.dumps(PLAN)}

    monkeypatch.setattr(discussion, "generate_text", mentor)
    state = client.post(chat + "/messages", json={
        "version": 0, "document": doc["text"], "text": "Belum tahu harus mulai dari mana"
    }).json()
    assert not state["plan"]["ready"]
    assert prompts[0]["discovery"]["skills"] == "Elektronika"
    assert client.post(chat + "/approve", json={"version": 1}).status_code == 409
    message = {"version": 1, "text": "Gua mau membandingkan sensor suhu dengan termometer untuk mengukur galat."}
    assert client.post(chat + "/messages", json=message).json()["plan"]["ready"]
    assert prompts[-1]["riwayat"][0]["document"] == doc["text"]
    assert not client.get(lit).json()["direction"]
    assert client.post(chat + "/messages", json=message).status_code == 409
    assert client.post(chat + "/approve", json={"version": 2}).status_code == 200
    assert client.post(chat + "/approve", json={"version": 3}).status_code == 409
    assert client.get(lit).json()["direction"]["keywords"] == PLAN["keywords"]
    assert client.get(root).json()["current_stage"] == "topic_exploration"
    assert len(client.get(chat).json()["turns"]) == 2
    assert not client.get(start(client) + "/discussion").json()["turns"]

    monkeypatch.setattr(literature, "search_all", lambda *args: (papers(), []))
    hits = client.post(lit + "/search", json={"query": PLAN["keywords"], "auto_select": True, "version": 0}).json()
    assert len(hits["selected_dois"]) == 10

    def writer(req, db):
        prompt = json.loads(req.messages[0].content)
        assert req.agent_key == "proposal_writer"
        assert prompt["arah_disepakati_mahasiswa"] == PLAN["summary"]
        assert "Rangkaian sensor suhu" not in req.messages[0].content
        assert len(prompt["sumber_metadata_dan_abstrak"]) == 10
        return {"content": json.dumps({"bab1": "Latar [S1]", "bab2": "Dasar", "bab3": "Uji"})}

    monkeypatch.setattr(proposal, "generate_text", writer)
    url = root + "/proposal/generate"
    client.post(url, json={"version": 1, "first_only": True}).raise_for_status()
    assert client.post(url, json={"version": 2, "first_only": True}).status_code == 409
    client.post(chat + "/messages", json={"version": 3, "text": "Ganti arah ke optik"}).raise_for_status()
    assert not client.get(lit).json()["direction"]
    assert client.get(chat).json()["approvals"][0]["turn_count"] == 2
    assert client.get(root + "/proposal").json()["sections"]["bab3"] == "Uji"


def papers():
    return [{"doi": f"10.1234/{i}", "title": f"Temperature sensor {i}", "year": 2024,
             "publisher": "Elsevier BV" if i < 12 else "Other", "is_open_access": i < 13,
             "abstract": "calibration " * 200} for i in range(15)]


def test_filtered_priorities_preserve_manual_choices(client, monkeypatch):
    lit = start(client) + "/literature"
    items = papers()
    items[0]["year"] = 2020
    items[1]["is_retracted"] = True
    monkeypatch.setattr(literature, "search_all", lambda *args: (items, []))
    filters = dict(query="sensor", auto_select=True, year_from=2023, open_only=True, elsevier_only=True)
    hits = client.post(lit + "/search", json={**filters, "version": 0}).json()
    assert set(hits["selected_dois"]) == {f"10.1234/{i}" for i in range(2, 12)}
    manual = hits["selected_dois"][1:] + ["10.1234/14"]
    client.put(lit + "/sources", json={"dois": manual, "version": 1}).raise_for_status()
    result = client.post(lit + "/search", json={**filters, "version": 2}).json()
    assert set(result["selected_dois"]) == set(manual)
    assert len(result["priority"]) == 9 and result["warnings"]


def test_bad_response_does_not_advance_discussion(client, monkeypatch):
    chat = start(client) + "/discussion"
    monkeypatch.setattr(discussion, "generate_text", lambda *a: {"content": "malformed"})
    assert client.post(chat + "/messages", json={"version": 0, "text": "Belum punya ide"}).status_code == 502
    assert client.get(chat).json()["version"] == 0


def test_manual_selection_can_expand_beyond_initial_ten(client, monkeypatch):
    root = start(client)
    rows = [{"doi": f"10.1234/{i}", "title": f"Temperature measurement {i}",
             "abstract": "temperature " * 240} for i in range(100)]
    monkeypatch.setattr(literature, "search_all", lambda *args: (rows, []))
    client.post(root + "/literature/search", json={"query": "temperature", "version": 0}).raise_for_status()
    client.put(root + "/literature/sources", json={
        "dois": [item["doi"] for item in rows], "version": 1
    }).raise_for_status()

    def generate(req, db):
        refs = json.loads(req.messages[0].content)["sumber_metadata_dan_abstrak"]
        assert len(refs) == 100 and refs[-1]["marker"] == "S100"
        return {"content": json.dumps({"bab1": "Latar [S100]", "bab2": "Teori", "bab3": "Uji"})}

    monkeypatch.setattr(proposal, "generate_text", generate)
    client.post(root + "/proposal/generate", json={"version": 2, "first_only": True}).raise_for_status()
