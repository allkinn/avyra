import json

import pytest

from backend.app.api.v1.routes import discussion, ideas, literature, proposal
from backend.tests.test_discussion import PLAN, start
from backend.tests.test_guided_workflow import create_project

QUERY = "temperature sensor calibration"


def paper(i):
    return {"title": f"Temperature sensor calibration {i}", "doi": f"10.1234/{i}",
            "abstract": f"Calibration of temperature sensor {i}", "is_open_access": True,
            "open_access_pdf": f"https://example.org/{i}", "publication_type": "article",
            "venue_type": "journal", "venue": "Sensor Journal", "year": 2024, "source": "OpenAlex"}


def mentor(req, db):
    data = json.loads(req.messages[0].content)
    assert data["discovery"]["skills"] == "Elektronika"
    if "artikel" not in data:
        return {"content": json.dumps({"query": QUERY, "reply": "Periksa kalibrasi sensor suhu."})}
    return {"content": json.dumps({"title": "Pengujian sensor suhu", "problem": "Galat sensor suhu",
            "alternatives": "Kalibrasi standar", "novelty": "Koreksi galat di lapangan",
            "test": "Bandingkan galat absolut", "reply": "Apa pembanding yang lu punya?",
            "evidence": [{"id": n, "role": f"Kontribusi {n}"} for n in (1, 2, 3)]})}


@pytest.fixture()
def flow(client, monkeypatch):
    root = start(client)
    monkeypatch.setattr(ideas, "generate_text", mentor)
    monkeypatch.setattr(ideas, "search_all", lambda *a: ([paper(i) for i in range(3)], []))
    monkeypatch.setattr(literature, "search_all", lambda *a: ([paper(i) for i in range(24)], []))
    return root


def choose(client, root):
    path = root + "/ideas"
    result = client.post(path+"/messages", json={"text": "Cari dari Discovery", "version": 0})
    result.raise_for_status()
    assert len(result.json()["turns"][0]["sources"]) == 3
    assert not client.get(root+"/literature").json()["selected_dois"]
    choice = {"index": 0, "version": 1, "discussion_version": 0, "literature_version": 0}
    client.post(path+"/accept", json=choice).raise_for_status()
    assert client.post(path+"/accept", json=choice).status_code == 409


def test_idea_to_twenty_open_journals_and_draft(client, flow, monkeypatch):
    choose(client, flow)
    lit, chat, draft = flow+"/literature", flow+"/discussion", flow+"/proposal/generate"
    seeds = [paper(i)["doi"] for i in range(3)]
    assert client.get(lit).json()["selected_dois"] == seeds
    assert client.post(draft, json={"version": 1}).status_code == 409

    def coach(req, db):
        assert "Koreksi galat" in json.loads(req.messages[0].content)["ide_terpilih"]
        return {"content": json.dumps(PLAN)}

    monkeypatch.setattr(discussion, "generate_text", coach)
    client.post(chat+"/messages", json={"text": "Gua bandingkan hasil sensor dengan termometer standar.", "version": 1}).raise_for_status()
    client.post(chat+"/approve", json={"version": 2}).raise_for_status()
    data = client.post(lit+"/search", json={"query": QUERY, "version": 1, "auto_select": True}).json()
    assert data["seeds"] == seeds and len(data["priority"]) == 17
    assert data["selected_dois"] == seeds + data["priority"]
    assert len(set(data["selected_dois"])) == 20

    def writer(req, db):
        refs = json.loads(req.messages[0].content)["sumber_metadata_dan_abstrak"]
        assert len(refs) == len({r["marker"] for r in refs}) == 20
        assert [r["title"] for r in refs[:3]] == [paper(i)["title"] for i in range(3)]
        return {"content": json.dumps({"bab1": "Masalah [S1]", "bab2": "Teori [S20]", "bab3": "Uji"})}

    monkeypatch.setattr(proposal, "generate_text", writer)
    client.post(draft, json={"version": 2, "first_only": True, "direction_version": 3}).raise_for_status()
    assert client.get(flow+"/proposal").json()["selected_dois"] == data["selected_dois"]


def test_manual_replacement_filters_and_protected_seeds(client, flow, monkeypatch):
    choose(client, flow)
    lit = flow+"/literature"
    query = {"query": QUERY, "version": 1, "auto_select": True}
    data = client.post(lit+"/search", json=query).json()
    selected = data["selected_dois"]
    for path in (lit, flow+"/proposal"):
        for invalid in (selected[1:], selected+["10.9999/missing"]):
            assert client.put(path+"/sources", json={"version": 2, "dois": invalid}).status_code == 422
    assert client.post(lit+"/remove", json={"doi": selected[0], "version": 2}).status_code == 409
    client.put(lit+"/sources", json={"version": 2, "dois": selected[:-1]}).raise_for_status()
    after = client.post(lit+"/search", json={**query, "version": 3}).json()
    assert selected[-1] not in after["selected_dois"] and len(after["selected_dois"]) == 20
    monkeypatch.setattr(literature, "search_all", lambda *a: ([], ["OpenAlex: HTTP 429", "Semantic Scholar: HTTP 429", "Europe PMC: HTTP 429"]))
    assert client.post(lit+"/search", json={**query, "version": 4}).status_code == 502
    assert client.get(lit).json()["selected_dois"] == after["selected_dois"]


def test_shortfall_and_invalid_evidence(client, flow, monkeypatch):
    choose(client, flow)
    invalid = [{"is_open_access": False}, {"open_access_pdf": "javascript:alert(1)"},
               {"is_retracted": True}, {"venue_type": "conference"}, {"is_open_access": None},
               {"doi": "https://doi.org/10.1234/0"}, {"title": paper(1)["title"]}]
    rows = [{**paper(i+4), **change} for i, change in enumerate(invalid)]
    monkeypatch.setattr(literature, "search_all", lambda *a: ([paper(3), *rows], []))
    data = client.post(flow+"/literature/search", json={"query": QUERY, "version": 1, "auto_select": True}).json()
    assert len(data["selected_dois"]) == 4 and "10–15" in data["warnings"][-1]
    assert client.post(flow+"/proposal/generate", json={"version": 2}).status_code == 409


def test_chat_insufficient_results_and_fake_ids(client, flow, monkeypatch):
    path = flow+"/ideas"
    pid = create_project(client)["id"]
    assert client.get(f"/api/v1/projects/{pid}/ideas").status_code == 409
    monkeypatch.setattr(ideas, "search_all", lambda *a: ([paper(1), paper(2)], []))
    turn = client.post(path+"/messages", json={"version": 0, "text": "Review sensor suhu"}).json()
    assert not turn["turns"][0]["sources"]
    choice = {"index": 0, "version": 1, "discussion_version": 0, "literature_version": 0}
    assert client.post(path+"/accept", json=choice).status_code == 422
    monkeypatch.setattr(ideas, "search_all", lambda *a: ([paper(i) for i in range(3)], []))

    def fake(req, db):
        assert json.loads(req.messages[0].content)["riwayat"][0]["text"] == "Review sensor suhu"
        result = json.loads(mentor(req, db)["content"])
        if "evidence" in result:
            result["evidence"][2]["id"] = 99
        return {"content": json.dumps(result)}

    monkeypatch.setattr(ideas, "generate_text", fake)
    assert client.post(path+"/messages", json={"version": 1, "text": "Cari alternatif"}).status_code == 502
    assert client.get(path).json()["version"] == 1


def test_openalex_journal_metadata_and_ranking(client, flow, monkeypatch):
    from litreview import sources

    choose(client, flow)
    monkeypatch.setattr(literature, "search_all", sources.search_all)

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": [
                {"title": ("Temperature sensor calibration" if i == 29 else "Sensor") + f" {i}",
                 "doi": f"https://doi.org/10.1234/{i}", "publication_year": 2024,
                 "type": "article", "is_retracted": i == 4,
                 "primary_location": {"source": {"display_name": "Journal", "type": "journal" if i != 5 else "conference"}},
                 "open_access": {"is_oa": i != 6, "oa_url": f"https://example.org/{i}"}}
                for i in range(4, 30)]}

    def get(url, params, **kwargs):
        assert url == sources.OPENALEX_URL and "is_oa:true" in params["filter"]
        return Response()

    monkeypatch.setattr(sources.requests, "get", get)
    data = client.post(flow+"/literature/search", json={"query": QUERY, "version": 1, "auto_select": True}).json()
    assert data["priority"][0] == "10.1234/29"
    assert len(data["selected_dois"]) == 20
    assert not set(data["selected_dois"]) & {"10.1234/4", "10.1234/5", "10.1234/6"}


def test_new_choice_invalidates_old_direction_and_keeps_draft(client, flow, monkeypatch):
    choose(client, flow)
    monkeypatch.setattr(discussion, "generate_text", lambda *a: {"content": json.dumps(PLAN)})
    client.post(flow+"/discussion/messages", json={"version": 1, "text": "Ukur suhu sensor dengan termometer pembanding"}).raise_for_status()
    client.post(flow+"/discussion/approve", json={"version": 2}).raise_for_status()
    monkeypatch.setattr(ideas, "search_all", lambda *a: ([paper(i) for i in range(5, 8)], []))
    client.post(flow+"/ideas/messages", json={"version": 2, "text": "Cari yang lain"}).raise_for_status()
    choice = dict(index=1, version=3, discussion_version=3, literature_version=1)
    client.put(flow+"/proposal", json={"version": 1, "sections": {"bab1": "Draf [S1]", "bab2": "", "bab3": ""}}).raise_for_status()
    assert client.post(flow+"/ideas/accept", json=choice).status_code == 409
    client.post(flow+"/ideas/accept", json={**choice, "literature_version": 2}).raise_for_status()
    data = client.get(flow+"/proposal").json()
    assert not data["direction"] and data["sections"]["bab1"] == "Draf [S1]"
    assert data["seeds"] == [paper(i)["doi"] for i in range(5, 8)]
    assert len(data["sources"]) == 6
    assert not client.get(flow+"/discussion").json()["plan"]


@pytest.mark.parametrize(("raw", "expected"), [
    ("robotics, navigation, sensors", "robotics navigation sensors"),
    ('robotics AND "obstacle avoidance"', "robotics obstacle avoidance"),
    ("IoT-based robotics (ESP32)", "IoT-based robotics ESP32"),
    (["mobile robots", "navigation"], "mobile robots navigation"),
    ("“robotics” OR navigation — sensors", "robotics navigation sensors"),
    ("", ""),
])
def test_robotics_search_formats(raw, expected):
    assert ideas.search_keywords(raw) == expected


@pytest.mark.parametrize("raw", ["robot user@example.com", "robot 0812-3456-7890",
                                 "https://example.com", "NIM 1234567", "AND OR", "robot 12345"])
def test_rejected_query_never_sent_to_openalex(client, flow, monkeypatch, raw):
    calls = []

    def invalid(req, db):
        calls.append(req.confirm_cloud_data_transfer)
        return {"content": json.dumps({"query": raw, "reply": "Coba robotika"})}

    monkeypatch.setattr(ideas, "generate_text", invalid)
    monkeypatch.setattr(ideas, "search_all", lambda *a: pytest.fail("unsafe search"))
    response = client.post(flow+"/ideas/messages", json={"version": 0, "text": "Sistem robotik"})
    response.raise_for_status()
    assert calls == [False, False]
    turn = response.json()["turns"][0]
    assert not turn["query"] and not turn["sources"] and "Belum ada yang dikirim" in turn["reply"]


def test_idea_repair_and_broader_search_after_cloud_confirmation(client, flow, monkeypatch):
    plans = iter(["robot someone@example.com", 'temperature AND "sensor calibration"'])
    searches = []

    def generate(req, db):
        if not req.confirm_cloud_data_transfer:
            raise ideas.HTTPException(428, "Konfirmasi diperlukan.")
        if "artikel" in json.loads(req.messages[0].content):
            return mentor(req, db)
        return {"content": json.dumps({"query": next(plans), "reply": "Mari teliti suhu."})}

    def search(query, *args):
        searches.append(query)
        return ([paper(1), paper(2)] if len(searches) == 1 else [paper(2), paper(3)]), []

    monkeypatch.setattr(ideas, "generate_text", generate)
    monkeypatch.setattr(ideas, "search_all", search)
    path = flow+"/ideas/messages"
    payload = {"version": 0, "text": "Cari dari Discovery"}
    assert client.post(path, json=payload).status_code == 428
    assert not searches
    response = client.post(path, json={**payload, "confirm_cloud_data_transfer": True})
    response.raise_for_status()
    turn = response.json()["turns"][0]
    assert searches == turn["searches"] == [QUERY, "temperature sensor"]
    assert len({s["paper"]["doi"] for s in turn["sources"]}) == 3


def test_robotics_search_no_extra_model_call_or_retry_on_rate_limit(client, flow, monkeypatch):
    calls = []

    def generate(req, db):
        calls.append(req.agent_key)
        return {"content": json.dumps({"query": "robotics, navigation, sensors", "reply": "Coba navigasi."})}

    def search(query, *args):
        calls.append(query)
        return [], ["OpenAlex: HTTP 429", "Semantic Scholar: HTTP 429", "Europe PMC: HTTP 429"]

    monkeypatch.setattr(ideas, "generate_text", generate)
    monkeypatch.setattr(ideas, "search_all", search)
    result = client.post(flow+"/ideas/messages", json={"version": 0, "text": "gua suka sistem robotik gitu"})
    assert result.status_code == 502 and "429" in result.json()["detail"]
    assert calls == ["topic_research", "robotics navigation sensors"]


def test_readiness_is_persisted_and_conflicts_are_rejected(client, flow):
    url = flow + "/literature"
    payload = {"version": 0, "question": "Bagaimana prioritas beban?", "supporting": "S1 mendukung",
               "opposing": "S2 menguji kondisi serupa", "status": "Kandidat gap"}
    result = client.put(url + "/readiness", json=payload)
    result.raise_for_status()
    assert client.get(url).json()["readiness"]["opposing"] == payload["opposing"]
    assert client.put(url + "/readiness", json=payload).status_code == 409
    assert client.put(url + "/readiness", json={**payload, "version": 1, "status": "Pasti baru"}).status_code == 422


def test_gap_ai_preview_and_cloud_consent(client, flow, monkeypatch):
    from backend.app.api.v1.routes import literature

    choose(client, flow)
    url = flow + "/literature/readiness/analyze"

    def model(req, db):
        if not req.confirm_cloud_data_transfer:
            raise literature.HTTPException(428, "Konfirmasi diperlukan.")
        prompt = json.loads(req.messages[0].content)
        assert len(prompt["referensi"]) == 3
        return {"content": json.dumps({"status": "Kandidat gap", "comparison": "Bandingkan [S1]",
            "supporting": "S1 membahas suhu", "opposing": "Belum ada data pembanding",
            "feasibility": "Uji termometer", "next_step": "Cari pembanding tambahan"})}

    monkeypatch.setattr(literature, "generate_text", model)
    payload = {"version": 1, "question": "Bagaimana validasi sensor suhu?"}
    assert client.post(url, json=payload).status_code == 428
    result = client.post(url, json={**payload, "confirm_cloud_data_transfer": True})
    result.raise_for_status()
    assert result.json()["analysis"]["status"] == "Kandidat gap"
    assert client.get(flow + "/literature").json()["readiness"] == {}
    assert client.post(url, json={**payload, "version": 0}).status_code == 409
