"""Phase 1 backend foundation tests for KisanAI."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    """Root endpoint should confirm the KisanAI backend is running."""
    response = client.get("/")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert "KisanAI" in body["message"]
    assert "running" in body["message"].lower()
    assert body["data"]["application"] == "KisanAI"
    assert body["data"]["version"] == "1.0.0"
    assert body["data"]["health"] == "/api/health"


def test_health_endpoint() -> None:
    """Health endpoint should return the exact expected healthy response."""
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "KisanAI",
        "version": "1.0.0",
    }


def test_application_availability_openapi_and_docs() -> None:
    """OpenAPI schema and Swagger UI docs should be available."""
    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    schema = openapi_response.json()
    assert schema["info"]["title"] == "KisanAI API"
    assert schema["info"]["version"] == "1.0.0"
    assert "/api/health" in schema["paths"]
    assert "/" in schema["paths"]

    docs_response = client.get("/docs")
    assert docs_response.status_code == 200
    assert "text/html" in docs_response.headers["content-type"]


def test_not_found_error_response_structure() -> None:
    """Unknown routes should return the standardized ErrorResponse schema."""
    response = client.get("/api/nonexistent-endpoint")

    assert response.status_code == 404
    body = response.json()
    assert body["status"] == "error"
    assert body["error"] == "Not Found"
    assert body["status_code"] == 404
    assert "detail" in body
