import os

import pytest
from fastapi.testclient import TestClient

os.environ["TESTING"] = "1"
os.environ["DOMAIN"] = "http://testserver"

from app import main  # noqa: E402


class FakeCursor:
    def __init__(self, storage):
        self.storage = storage
        self.result = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params=None):
        if "SELECT 1 FROM urls WHERE code = %s" in query:
            code = params[0]
            self.result = (1,) if code in self.storage else None
        elif "INSERT INTO urls (code, long_url) VALUES (%s, %s)" in query:
            code, long_url = params
            self.storage[code] = long_url
            self.result = None
        elif "UPDATE urls SET accessed_count = accessed_count + 1 WHERE code = %s RETURNING long_url" in query:
            code = params[0]
            value = self.storage.get(code)
            self.result = (value,) if value else None
        else:
            if query.startswith("SELECT 1"):
                self.result = (1,)
            else:
                self.result = None

    def fetchone(self):
        return self.result


class FakeDB:
    def __init__(self):
        self.storage = {}

    def cursor(self):
        return FakeCursor(self.storage)

    def commit(self):
        return None

    def close(self):
        return None


class FakeRedis:
    def __init__(self):
        self.storage = {}

    def ping(self):
        return True

    def get(self, key):
        return self.storage.get(key)

    def setex(self, key, ttl, value):
        self.storage[key] = value

    def close(self):
        return None


def setup_fake_dependencies():
    """Setup fake dependencies before each test."""
    main.db_conn = FakeDB()
    main.redis_client = FakeRedis()


def teardown_fake_dependencies():
    """Cleanup after test."""
    main.db_conn = None
    main.redis_client = None


@pytest.fixture()
def client():
    """Test client with fake dependencies injected."""
    setup_fake_dependencies()
    with TestClient(main.app) as test_client:
        yield test_client
    teardown_fake_dependencies()


class TestURLShortener:
    """Tests for URL shortener endpoints."""

    def test_shorten_and_redirect(self, client):
        """Test POST /shorten and GET /{code} redirect flow."""
        response = client.post(
            "/shorten",
            json={"url": "https://www.example.com/very/long/path"}
        )
        assert response.status_code == 201
        payload = response.json()
        assert "code" in payload
        assert "short_url" in payload
        assert payload["short_url"].endswith(payload["code"])

        redirect = client.get(f"/{payload['code']}", follow_redirects=False)
        assert redirect.status_code in (301, 302)
        assert redirect.headers["location"] == "https://www.example.com/very/long/path"

    def test_redirect_not_found(self, client):
        """Test GET /{code} returns 404 for missing code."""
        response = client.get("/does-not-exist", follow_redirects=False)
        assert response.status_code == 404

    def test_shorten_invalid_url(self, client):
        """Test POST /shorten rejects invalid URL payloads."""
        response = client.post("/shorten", json={"url": "not-a-url"})
        assert response.status_code == 422

    def test_health_endpoint(self, client):
        """Test GET /health returns healthy response."""
        response = client.get("/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "healthy"
        assert payload["database"] == "healthy"
        assert payload["cache"] == "healthy"

    def test_metrics_endpoint(self, client):
        """Test GET /metrics returns Prometheus metrics."""
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "http_requests_total" in response.text
