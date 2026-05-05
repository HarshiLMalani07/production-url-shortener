import os
import time
import logging
import secrets
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel, HttpUrl
import psycopg2
import redis
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "shortener")
DB_USER = os.getenv("DB_USER", "shortener_user")
DB_PASSWORD = os.getenv("DB_PASSWORD")
TESTING = os.getenv("TESTING", "0") == "1"

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_CACHE_TTL = 86400  # 24 hours

DOMAIN = os.getenv("DOMAIN", "http://localhost")

# Metrics
http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"]
)
http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"]
)
app_uptime_seconds = Gauge("app_uptime_seconds", "Application uptime in seconds")
db_health = Gauge("db_health", "Database health (1=healthy, 0=unhealthy)")
redis_health = Gauge("redis_health", "Redis health (1=healthy, 0=unhealthy)")

start_time = time.time()

# Request models
class ShortenRequest(BaseModel):
    url: HttpUrl

class ShortenResponse(BaseModel):
    code: str
    short_url: str

class HealthResponse(BaseModel):
    status: str
    uptime_seconds: float
    database: str
    cache: str
    timestamp: str

# Database connection pool
db_conn = None
redis_client = None


def _record_metrics(method: str, path: str, status: int, duration: float) -> None:
    http_request_duration_seconds.labels(method=method, path=path).observe(duration)
    http_requests_total.labels(method=method, path=path, status=str(status)).inc()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global db_conn, redis_client
    
    if TESTING:
        logger.info("Running in TESTING mode; skipping external connections")
        yield
        return

    try:
        if not DB_PASSWORD:
            raise RuntimeError("DB_PASSWORD is required")
        db_conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            connect_timeout=5
        )
        logger.info("Connected to PostgreSQL")
        _init_db()
    except Exception as e:
        logger.error(f"Failed to connect to PostgreSQL: {e}")
        raise

    try:
        redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_DB,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )
        redis_client.ping()
        logger.info("Connected to Redis")
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}")
        raise

    yield
    
    # Shutdown
    try:
        if db_conn:
            db_conn.close()
    except Exception as e:
        logger.error(f"Error closing database: {e}")
    
    try:
        if redis_client:
            redis_client.close()
    except Exception as e:
        logger.error(f"Error closing Redis: {e}")

app = FastAPI(title="URL Shortener", lifespan=lifespan)

def _init_db():
    """Initialize database schema."""
    if not db_conn:
        return
    with db_conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS urls (
                id SERIAL PRIMARY KEY,
                code VARCHAR(10) UNIQUE NOT NULL,
                long_url TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                accessed_count INTEGER DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_code ON urls(code);
        """)
        db_conn.commit()
        logger.info("Database schema initialized")

def _generate_code() -> str:
    """Generate a unique short code."""
    while True:
        code = secrets.token_urlsafe(6)[:8]
        if not _code_exists(code):
            return code

def _code_exists(code: str) -> bool:
    """Check if code already exists in database."""
    if not db_conn:
        return False
    with db_conn.cursor() as cur:
        cur.execute("SELECT 1 FROM urls WHERE code = %s", (code,))
        return cur.fetchone() is not None

def _get_url_from_cache(code: str) -> str | None:
    """Get URL from Redis cache."""
    if not redis_client:
        return None
    try:
        return redis_client.get(f"url:{code}")
    except Exception as e:
        logger.warning(f"Cache lookup failed for {code}: {e}")
        return None

def _set_url_in_cache(code: str, url: str):
    """Set URL in Redis cache."""
    if not redis_client:
        return
    try:
        redis_client.setex(f"url:{code}", REDIS_CACHE_TTL, url)
    except Exception as e:
        logger.warning(f"Cache set failed for {code}: {e}")

def _get_url_from_db(code: str) -> str | None:
    """Get URL from database and increment access count."""
    if not db_conn:
        return None
    try:
        with db_conn.cursor() as cur:
            cur.execute(
                "UPDATE urls SET accessed_count = accessed_count + 1 WHERE code = %s RETURNING long_url",
                (code,)
            )
            result = cur.fetchone()
            db_conn.commit()
            return result[0] if result else None
    except Exception as e:
        logger.error(f"Database lookup failed for {code}: {e}")
        return None

def _check_db_health() -> bool:
    """Check database connection health."""
    if not db_conn:
        return False
    try:
        with db_conn.cursor() as cur:
            cur.execute("SELECT 1")
        return True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False

def _check_redis_health() -> bool:
    """Check Redis connection health."""
    if not redis_client:
        return False
    try:
        redis_client.ping()
        return True
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return False

@app.post("/shorten", response_model=ShortenResponse, status_code=201)
async def shorten(request: ShortenRequest):
    """Shorten a long URL."""
    logger.info(f"POST /shorten received: {request.url}")
    start = time.time()
    status_code = 500
    try:
        code = _generate_code()
        long_url = str(request.url)

        if not db_conn:
            raise HTTPException(status_code=503, detail="Database unavailable")

        with db_conn.cursor() as cur:
            cur.execute(
                "INSERT INTO urls (code, long_url) VALUES (%s, %s)",
                (code, long_url)
            )
            db_conn.commit()

        # Cache the mapping
        _set_url_in_cache(code, long_url)

        short_url = f"{DOMAIN}/{code}"
        status_code = 201

        return ShortenResponse(code=code, short_url=short_url)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Shorten failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to shorten URL")
    finally:
        _record_metrics("POST", "/shorten", status_code, time.time() - start)

@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint with dependency status."""
    db_ok = _check_db_health()
    redis_ok = _check_redis_health()
    uptime = time.time() - start_time

    db_health.set(1 if db_ok else 0)
    redis_health.set(1 if redis_ok else 0)
    app_uptime_seconds.set(uptime)

    overall_status = "healthy" if (db_ok and redis_ok) else "degraded"
    status_code = 200 if overall_status == "healthy" else 503

    _record_metrics("GET", "/health", status_code, 0.0)

    return JSONResponse(
        status_code=status_code,
        content=HealthResponse(
            status=overall_status,
            uptime_seconds=uptime,
            database="healthy" if db_ok else "unhealthy",
            cache="healthy" if redis_ok else "unhealthy",
            timestamp=datetime.utcnow().isoformat() + "Z"
        ).model_dump()
    )

@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    _record_metrics("GET", "/metrics", 200, 0.0)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/")
async def root():
    """Root endpoint."""
    return {"service": "URL Shortener", "status": "running"}


@app.get("/{code}")
async def redirect(code: str):
    """Redirect to the original URL."""
    start = time.time()
    status_code = 404
    try:
        # Cache-first approach
        long_url = _get_url_from_cache(code)

        if not long_url:
            long_url = _get_url_from_db(code)
            if long_url:
                _set_url_in_cache(code, long_url)

        if long_url:
            status_code = 301
            return RedirectResponse(url=long_url, status_code=301)
        else:
            raise HTTPException(status_code=404, detail="Short code not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Redirect failed for {code}: {e}")
        status_code = 500
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        _record_metrics("GET", "/{code}", status_code, time.time() - start)
