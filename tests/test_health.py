"""LeadPilot Nexus - health & basic page tests."""


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["application"] == "LeadPilot Nexus"


def test_dashboard_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"LeadPilot" in response.content


def test_docs_available(client):
    response = client.get("/docs")
    assert response.status_code == 200


def test_dashboard_stats_endpoint(client):
    response = client.get("/api/dashboard/stats")
    assert response.status_code == 200
    body = response.json()
    assert "total_leads" in body
    assert "status_distribution" in body
