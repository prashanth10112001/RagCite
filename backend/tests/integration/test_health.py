import pytest

pytestmark = pytest.mark.integration


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["service"] == "RagCite"


def test_readiness_endpoint(client):
    response = client.get("/ready")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ready"
    assert data["database"] == "connected"


def test_openapi_available(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    data = response.json()

    assert "/api/auth/login" in data["paths"]

    assert "/api/workspaces" in data["paths"]


def test_request_id_header(client):
    response = client.get("/health")

    assert response.status_code == 200

    assert response.headers.get("X-Request-ID")
