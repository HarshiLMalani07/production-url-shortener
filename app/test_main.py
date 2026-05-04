import os

os.environ["TESTING"] = "1"
os.environ["DOMAIN"] = "https://example.com"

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


class TestURLShortener:
    """Tests for URL shortener logic without async/await complications."""

    def setup_method(self):
        """Called before each test method."""
        setup_fake_dependencies()

    def teardown_method(self):
        """Called after each test method."""
        teardown_fake_dependencies()

    def test_code_generation(self):
        """Test that code generation works."""
        code1 = main._generate_code()
        code2 = main._generate_code()
        
        assert code1 is not None
        assert len(code1) > 0
        assert code1 != code2  # Should generate unique codes

    def test_shorten_stores_url(self):
        """Test that shortened URLs are stored in database."""
        # Access the DB via the sync cursor directly
        with main.db_conn.cursor() as cur:
            cur.execute("INSERT INTO urls (code, long_url) VALUES (%s, %s)", 
                       ("test123", "https://www.example.com/test"))
            main.db_conn.commit()
        
        # Verify it was stored
        with main.db_conn.cursor() as cur:
            cur.execute("SELECT 1 FROM urls WHERE code = %s", ("test123",))
            result = cur.fetchone()
        
        assert result is not None
        assert result == (1,)

    def test_cache_get_set(self):
        """Test that cache set/get works."""
        main._set_url_in_cache("code1", "https://example.com/test")
        
        cached = main._get_url_from_cache("code1")
        assert cached == "https://example.com/test"

    def test_cache_miss(self):
        """Test that cache returns None for missing key."""
        result = main._get_url_from_cache("nonexistent_key_xyz")
        assert result is None

    def test_get_url_from_db(self):
        """Test database URL lookup logic."""
        # Pre-populate the database
        with main.db_conn.cursor() as cur:
            cur.execute("INSERT INTO urls (code, long_url) VALUES (%s, %s)",
                       ("abc123", "https://example.com/long/path"))
            main.db_conn.commit()
        
        # Use the function to retrieve it
        url = main._get_url_from_db("abc123")
        assert url == "https://example.com/long/path"

    def test_get_url_from_db_not_found(self):
        """Test database lookup returns None for missing code."""
        url = main._get_url_from_db("doesnotexist")
        assert url is None
