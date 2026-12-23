def test_create_and_list_research_project(client):
    created = client.post(
        "/api/v1/projects",
        json={
            "title": "Karakterisasi sensor suhu",
            "academic_profile_id": "fisika-elektronika-instrumentasi",
            "student_context": {"interest": "sensor dan instrumentasi"},
        },
    )

    assert created.status_code == 201
    project = created.json()
    assert project["title"] == "Karakterisasi sensor suhu"
    assert project["current_stage"] == "discovery"
    assert project["status"] == "active"
    assert project["student_context"]["interest"] == "sensor dan instrumentasi"

    listed = client.get("/api/v1/projects")
    assert listed.status_code == 200
    assert any(item["id"] == project["id"] for item in listed.json())


def test_student_can_start_without_research_title(client):
    created = client.post("/api/v1/projects", json={})
    assert created.status_code == 201
    assert created.json()["title"] == "Riset Baru"
    assert created.json()["current_stage"] == "discovery"


def test_create_project_rejects_unknown_profile(client):
    response = client.post(
        "/api/v1/projects",
        json={"title": "Proyek", "academic_profile_id": "missing-profile"},
    )
    assert response.status_code == 422


def test_get_and_update_project(client):
    created = client.post("/api/v1/projects", json={"title": "Riset awal"})
    project_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"title": "Riset diperbarui", "student_context": {"resources": ["lab"]}},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Riset diperbarui"
    assert updated.json()["student_context"]["resources"] == ["lab"]

    fetched = client.get(f"/api/v1/projects/{project_id}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == project_id


def test_unknown_project_returns_404(client):
    response = client.get("/api/v1/projects/no-such-project")
    assert response.status_code == 404
