def create_project(client):
    response = client.post("/api/v1/projects", json={})
    assert response.status_code == 201
    return response.json()


def complete_discovery(client, project_id):
    answers = [
        "Sensor",
        "Elektronika",
        "Eksperimen",
        "Laboratorium",
        "Sekitar satu juta rupiah",
        "Empat bulan",
        "Tidak ingin melibatkan responden manusia",
    ]
    for answer in answers:
        response = client.post(
            f"/api/v1/projects/{project_id}/discovery/messages",
            json={"content": answer},
        )
        assert response.status_code == 200


def test_discovery_starts_as_chat_without_upload(client):
    project = create_project(client)
    response = client.get(f"/api/v1/projects/{project['id']}/discovery")
    assert response.status_code == 200
    data = response.json()
    assert data["completed"] is False
    assert data["current_field"] == "interests"
    assert "belum punya ide" in data["next_question"].lower()
    assert data["messages"][0]["role"] == "assistant"


def test_discovery_persists_answers_and_moves_to_topic_stage(client):
    project = create_project(client)
    project_id = project["id"]
    complete_discovery(client, project_id)

    data = client.get(f"/api/v1/projects/{project_id}/discovery").json()
    assert data["completed"] is True
    project_after = client.get(f"/api/v1/projects/{project_id}").json()
    assert project_after["current_stage"] == "topic_exploration"
    assert len(project_after["student_context"]) == 7


def test_supervisor_revision_and_approval_loop(client):
    project = create_project(client)
    project_id = project["id"]
    complete_discovery(client, project_id)

    submitted = client.post(
        f"/api/v1/projects/{project_id}/submit-to-supervisor",
        json={
            "topic_brief": (
                "Pengembangan sistem sensor suhu berbasis serat optik untuk monitoring lingkungan."
            )
        },
    )
    assert submitted.status_code == 200

    review = client.post(
        f"/api/v1/projects/{project_id}/supervisor-reviews",
        json={
            "feedback_text": "Perjelas variabel terukur dan pembanding.",
            "decision": "changes_requested",
        },
    )
    assert review.status_code == 201
    round_one = review.json()
    assert round_one["round_number"] == 1

    resubmitted = client.post(
        f"/api/v1/projects/{project_id}/supervisor-reviews/{round_one['id']}/resubmit",
        json={"revision_summary": "Variabel dan pembanding sudah diperjelas."},
    )
    assert resubmitted.status_code == 200
    assert resubmitted.json()["status"] == "resubmitted"

    approved = client.post(
        f"/api/v1/projects/{project_id}/supervisor-reviews",
        json={
            "feedback_text": "Topik sudah disetujui.",
            "decision": "approved",
        },
    )
    assert approved.status_code == 201
    assert approved.json()["round_number"] == 2

    started = client.post(f"/api/v1/projects/{project_id}/start-proposal")
    assert started.status_code == 200
    assert started.json()["current_stage"] == "proposal_drafting"


def test_proposal_is_locked_until_supervisor_approval(client):
    project = create_project(client)
    response = client.post(f"/api/v1/projects/{project['id']}/start-proposal")
    assert response.status_code == 409


def test_clarification_keeps_history_without_filling_profile(client):
    url = f"/api/v1/projects/{create_project(client)['id']}/discovery"
    for answer in [
        "tes",
        "halo",
        "???",
        "asdf",
        "aku suka makan nasi",
        "belum punya ide",
        "contoh sensor?",
    ]:
        data = client.post(url + "/messages", json={"content": answer}).json()
        assert data["current_field"] == "interests"
        assert data["student_context"] == {}
        assert data["messages"][-2]["content"] == answer
    data = client.post(url + "/messages", json={"content": "PLTS"}).json()
    assert "PLTS" in data["next_question"]
    assert data["current_field"] == "skills"
    assert client.post(url + "/messages", json={"content": "tes"}).json()["student_context"] == {
        "interests": "PLTS"
    }
    assert (
        client.post(
            url + "/messages", json={"content": "Python", "expected_field": "interests"}
        ).status_code
        == 409
    )


def test_correct_old_answer_without_repeating_everything(client):
    pid = create_project(client)["id"]
    url = f"/api/v1/projects/{pid}/discovery"
    complete_discovery(client, pid)
    before = client.get(url).json()
    reopened = client.post(url + "/revisit/interests").json()
    assert not reopened["completed"]
    assert len(reopened["student_context"]) == 6
    assert reopened["messages"][:-1] == before["messages"]
    after = client.post(url + "/messages", json={"content": "Optik"}).json()
    assert after["completed"]
    assert after["student_context"] == {**before["student_context"], "interests": "Optik"}
    client.post(
        f"/api/v1/projects/{pid}/submit-to-supervisor",
        json={"topic_brief": "Pengukuran intensitas cahaya dengan fotodioda."},
    ).raise_for_status()
    assert client.post(url + "/revisit/interests").status_code == 409


def test_discovery_ai_consent_and_invalid_response(client, monkeypatch):
    from backend.app.ai.domain import GenerationResult
    from backend.app.api.v1.routes import ai

    pid = create_project(client)["id"]
    url = f"/api/v1/projects/{pid}/discovery"
    monkeypatch.setenv("AVYRA_OPENAI_API_KEY", "dummy")
    row = client.post(
        "/api/v1/ai/connections", json={"provider": "openai", "connection_type": "managed"}
    ).json()
    monkeypatch.setattr(
        ai, "resolve_target", lambda db, **kw: (db.get(ai.AIProviderConnection, row["id"]), "mock")
    )
    responses = iter(
        [
            "invalid",
            '{"accepted":false,"reply":"Mau mengukur apa?"}',
            '{"accepted":true,"reply":"Pernah pakai alat ukur?"}',
        ]
    )

    def fake(db, request, connection):
        assert "sensor" in request.messages[0].content
        return GenerationResult(next(responses), "openai", "mock")

    monkeypatch.setattr(ai, "gateway_generate", fake)
    payload = {"content": "sensor", "use_ai": True}
    assert client.post(url + "/messages", json=payload).status_code == 403
    client.patch("/api/v1/ai/preferences", json={"cloud_allowed": True}).raise_for_status()
    assert client.post(url + "/messages", json=payload).status_code == 428
    payload["confirm_cloud_data_transfer"] = True
    assert client.post(url + "/messages", json=payload).status_code == 502
    assert len(client.get(url).json()["messages"]) == 1
    data = client.post(url + "/messages", json=payload).json()
    assert data["current_field"] == "interests"
    assert data["next_question"] == "Mau mengukur apa?"
    data = client.post(url + "/messages", json={**payload, "content": "sensor suhu"}).json()
    assert data["student_context"] == {"interests": "sensor suhu"}
    assert data["current_field"] == "skills"


def test_delete_one_project_preserves_other_data(client):
    from backend.app.core.database import get_db
    from backend.app.models.conversation import ProjectMessage
    from backend.app.models.supervisor_review import SupervisorReview
    from sqlalchemy import select

    root = "/api/v1/projects/"
    pid, other = create_project(client)["id"], create_project(client)["id"]
    complete_discovery(client, pid)
    client.post(
        root + pid + "/submit-to-supervisor",
        json={"topic_brief": "Pengukuran suhu menggunakan sensor inframerah."},
    ).raise_for_status()
    client.post(
        root + pid + "/supervisor-reviews",
        json={"feedback_text": "Sudah bagus.", "decision": "approved"},
    ).raise_for_status()
    before = client.get(root + other + "/discovery").json()
    assert client.delete(root + pid).status_code == 204
    assert client.delete(root + pid).status_code == 404
    assert client.get(root + pid + "/discovery").status_code == 404
    assert client.get(root + other + "/discovery").json() == before
    for db in client.app.dependency_overrides[get_db]():
        for model in (ProjectMessage, SupervisorReview):
            assert not db.scalar(select(model).where(model.project_id == pid))


def test_offline_answers_are_field_specific(client):
    url = f"/api/v1/projects/{create_project(client)['id']}/discovery/messages"
    for answer, expected in [
        ("Aku nggak suka sensor", "interests"),
        ("catat: spektroskopi Raman", "skills"),
        ("500 ribu", "skills"),
        ("Python", "method_preference"),
        ("Python", "method_preference"),
        ("simulasi", "facilities"),
        ("laptop", "budget"),
        ("tes", "budget"),
        ("Python", "budget"),
        ("belum tahu", "timeline"),
        ("belum tahu", "constraints"),
        ("nggak ada", None),
    ]:
        assert client.post(url, json={"content": answer}).json()["current_field"] == expected


def test_obvious_joke_with_relevant_words_does_not_advance_even_in_ai_mode(client, monkeypatch):
    from backend.app.api.v1.routes import discovery

    def unexpected_model_call(*args, **kwargs):
        raise AssertionError("Obvious test messages should not reach the model")

    monkeypatch.setattr(discovery, "generate_text", unexpected_model_call)
    url = f"/api/v1/projects/{create_project(client)['id']}/discovery"
    for answer in ("wleee", "wlee sensor", "wkwkwk energi", "asdf listrik"):
        result = client.post(url + "/messages", json={"content": answer, "use_ai": True})
        assert result.status_code == 200
        assert result.json()["current_field"] == "interests"
        assert result.json()["student_context"] == {}
    result = client.post(url + "/messages", json={"content": "sensor suhu"})
    assert result.json()["current_field"] == "skills"
