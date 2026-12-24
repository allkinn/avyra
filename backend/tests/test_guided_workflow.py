def make_project(client):
    response = client.post("/api/v1/projects", json={})
    assert response.status_code == 201
    return response.json()

def test_discovery_starts_as_chat_without_upload(client):
    project = make_project(client)
    response = client.get(f"/api/v1/projects/{project['id']}/discovery")
    assert response.status_code == 200
    data = response.json()
    assert data["completed"] is False
    assert data["current_field"] == "interests"
    assert "belum punya ide" in data["next_question"].lower()
    assert data["messages"][0]["role"] == "assistant"

def test_discovery_persists_answers_and_moves_to_topic_stage(client):
    project = make_project(client)
    pid = project["id"]
    answers = ["Sensor", "Python dan elektronika", "Eksperimen", "Laboratorium kampus", "Sekitar satu juta", "Empat bulan", "Tidak melibatkan responden manusia"]
    for answer in answers:
        response = client.post(f"/api/v1/projects/{pid}/discovery/messages", json={"content": answer})
        assert response.status_code == 200
    data = response.json()
    assert data["completed"] is True
    persisted = client.get(f"/api/v1/projects/{pid}").json()
    assert persisted["current_stage"] == "topic_exploration"
    assert len(persisted["student_context"]) == 7

def test_supervisor_revision_and_approval_loop(client):
    project = make_project(client); pid = project["id"]
    for answer in ["Sensor", "Elektronika", "Eksperimen", "Lab", "1 juta", "4 bulan", "No human subjects"]:
        client.post(f"/api/v1/projects/{pid}/discovery/messages", json={"content": answer})
    submitted = client.post(f"/api/v1/projects/{pid}/submit-to-supervisor", json={"topic_brief": "Pengembangan sistem sensor suhu berbasis serat optik untuk monitoring lingkungan."})
    assert submitted.status_code == 200
    review = client.post(f"/api/v1/projects/{pid}/supervisor-reviews", json={"feedback_text": "Perjelas variabel terukur dan pembanding.", "decision": "changes_requested"})
    assert review.status_code == 201
    item = review.json()
    assert item["round_number"] == 1
    resubmitted = client.post(f"/api/v1/projects/{pid}/supervisor-reviews/{item['id']}/resubmit", json={"revision_summary": "Variabel dan pembanding sudah diperjelas."})
    assert resubmitted.status_code == 200
    approved = client.post(f"/api/v1/projects/{pid}/supervisor-reviews", json={"feedback_text": "Topik sudah disetujui.", "decision": "approved"})
    assert approved.status_code == 201
    assert approved.json()["round_number"] == 2
    started = client.post(f"/api/v1/projects/{pid}/start-proposal")
    assert started.status_code == 200
    assert started.json()["current_stage"] == "proposal_drafting"

def test_proposal_is_locked_until_supervisor_approval(client):
    project = make_project(client)
    response = client.post(f"/api/v1/projects/{project['id']}/start-proposal")
    assert response.status_code == 409
