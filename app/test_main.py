import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

@pytest.mark.asyncio
async def test_root():
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["service"] == "URL Shortener"

@pytest.mark.asyncio
async def test_shorten_valid_url():
    """Test shortening a valid URL."""
    response = client.post("/shorten", json={"url": "https://www.example.com/very/long/path"})
    assert response.status_code == 200
    data = response.json()
    assert "code" in data
    assert "short_url" in data
    assert len(data["code"]) > 0
    assert data["short_url"].endswith(data["code"])

@pytest.mark.asyncio
async def test_shorten_invalid_url():
    """Test shortening an invalid URL."""
    response = client.post("/shorten", json={"url": "not-a-valid-url"})
    assert response.status_code == 422

@pytest.mark.asyncio
async def test_redirect_not_found():
    """Test redirect with non-existent code."""
    response = client.get("/nonexistent", follow_redirects=False)
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_health_endpoint():
    """Test health endpoint returns valid response."""
    response = client.get("/health")
    assert response.status_code in [200, 503]
    data = response.json()
    assert "status" in data
    assert "uptime_seconds" in data
    assert "database" in data
    assert "cache" in data

@pytest.mark.asyncio
async def test_metrics_endpoint():
    """Test metrics endpoint returns prometheus format."""
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"http_requests_total" in response.content
