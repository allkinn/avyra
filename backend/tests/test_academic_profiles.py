def test_list_academic_profiles_contains_unhas_physics_pilot(client):
    response = client.get("/api/v1/academic-profiles")

    assert response.status_code == 200
    profiles = response.json()
    assert any(
        profile["profile_id"] == "fisika-elektronika-instrumentasi"
        and profile["institution"] == "Universitas Hasanuddin"
        for profile in profiles
    )


def test_read_academic_profile_returns_draft_metadata(client):
    response = client.get("/api/v1/academic-profiles/fisika-elektronika-instrumentasi")

    assert response.status_code == 200
    profile = response.json()
    assert profile["profile_version"] == "0.4.0-draft"
    assert profile["formal_program_name"] == "Program Studi Sarjana Fisika"
    assert profile["proposal_structure"]["provisional_default"] == []


def test_unknown_academic_profile_returns_404(client):
    response = client.get("/api/v1/academic-profiles/not-a-real-profile")
    assert response.status_code == 404
