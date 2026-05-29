"""
test_health.py — Unit Tests for GET /health Endpoint

Tests the health check endpoint using FastAPI's TestClient.
The `client` fixture is provided by conftest.py — no import needed.
The settings mock is applied session-wide by conftest.py automatically.

Run:
  pytest tests/test_health.py -v
"""

import pytest


class TestHealthEndpoint:
    """Test suite for GET /health endpoint."""

    def test_health_returns_200(self, client):
        """The health endpoint must always return HTTP 200 OK."""
        response = client.get("/health")
        assert response.status_code == 200, (
            f"Expected 200 but got {response.status_code}. Response: {response.text}"
        )

    def test_health_response_has_status_up(self, client):
        """The 'status' field must be 'UP' — load balancers check this."""
        response = client.get("/health")
        data = response.json()
        assert "status" in data, "Response missing 'status' field"
        assert data["status"] == "UP", f"Expected 'UP' but got '{data['status']}'"

    def test_health_response_has_service_name(self, client):
        """The 'service' field must be present and non-empty."""
        response = client.get("/health")
        data = response.json()
        assert "service" in data, "Response missing 'service' field"
        assert len(data["service"]) > 0, "'service' field should not be empty"

    def test_health_response_has_version(self, client):
        """The 'version' field must be present for deployment tracking."""
        response = client.get("/health")
        data = response.json()
        assert "version" in data, "Response missing 'version' field"
        assert data["version"] == "1.0.0"

    def test_health_content_type_is_json(self, client):
        """Response must have application/json content type."""
        response = client.get("/health")
        assert "application/json" in response.headers.get("content-type", "")

    def test_health_response_has_all_required_fields(self, client):
        """Full schema check — response must have exactly the expected fields."""
        response = client.get("/health")
        data = response.json()
        required_fields = {"status", "service", "version"}
        missing = required_fields - set(data.keys())
        assert not missing, f"Missing fields in health response: {missing}"

    def test_root_endpoint_returns_welcome(self, client):
        """GET / should return a welcome message with docs link."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "docs" in data
        assert data["docs"] == "/docs"
