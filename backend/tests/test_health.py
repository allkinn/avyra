def test_health_reports_api_and_database(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "avyra-api"
    assert payload["database"] == "connected"
