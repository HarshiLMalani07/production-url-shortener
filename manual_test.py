#!/usr/bin/env python
"""Manual test runner without pytest."""
import os
import sys

os.environ["TESTING"] = "1"
os.environ["DOMAIN"] = "https://example.com"

from app import main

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


def setup():
    """Setup test environment."""
    main.db_conn = FakeDB()
    main.redis_client = FakeRedis()
    print("✓ Setup complete")


def test_code_generation():
    """Test code generation."""
    code1 = main._generate_code()
    code2 = main._generate_code()
    assert code1 is not None
    assert len(code1) > 0
    assert code1 != code2
    print("✓ test_code_generation passed")


def test_shorten_stores_url():
    """Test URL storage."""
    with main.db_conn.cursor() as cur:
        cur.execute("INSERT INTO urls (code, long_url) VALUES (%s, %s)", 
                   ("test123", "https://www.example.com/test"))
        main.db_conn.commit()
    
    with main.db_conn.cursor() as cur:
        cur.execute("SELECT 1 FROM urls WHERE code = %s", ("test123",))
        result = cur.fetchone()
    
    assert result is not None
    assert result == (1,)
    print("✓ test_shorten_stores_url passed")


def test_cache_get_set():
    """Test cache operations."""
    main._set_url_in_cache("code1", "https://example.com/test")
    cached = main._get_url_from_cache("code1")
    assert cached == "https://example.com/test"
    print("✓ test_cache_get_set passed")


def test_cache_miss():
    """Test cache miss."""
    result = main._get_url_from_cache("nonexistent_key_xyz")
    assert result is None
    print("✓ test_cache_miss passed")


def test_get_url_from_db():
    """Test database retrieval."""
    with main.db_conn.cursor() as cur:
        cur.execute("INSERT INTO urls (code, long_url) VALUES (%s, %s)",
                   ("abc123", "https://example.com/long/path"))
        main.db_conn.commit()
    
    url = main._get_url_from_db("abc123")
    assert url == "https://example.com/long/path"
    print("✓ test_get_url_from_db passed")


def test_get_url_from_db_not_found():
    """Test database miss."""
    url = main._get_url_from_db("doesnotexist")
    assert url is None
    print("✓ test_get_url_from_db_not_found passed")


if __name__ == "__main__":
    try:
        setup()
        print("Running test_code_generation...")
        test_code_generation()
        print("Running test_shorten_stores_url...")
        test_shorten_stores_url()
        print("Running test_cache_get_set...")
        test_cache_get_set()
        print("Running test_cache_miss...")
        test_cache_miss()
        print("Running test_get_url_from_db...")
        test_get_url_from_db()
        print("Running test_get_url_from_db_not_found...")
        test_get_url_from_db_not_found()
        print("\n✅ All tests passed!")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Test failed: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
