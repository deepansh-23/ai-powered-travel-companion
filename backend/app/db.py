"""Async PostgreSQL (Neon / Aiven) connection.

Uses SQLAlchemy 2 + asyncpg with TLS verification (system CAs for Neon and
standard cloud Postgres, or ca.pem when connecting to Aiven). If no database is
configured the app still starts; only features that need accounts return 503.
"""

import contextlib
import logging
import ssl
import time
from pathlib import Path
from typing import AsyncIterator, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import HTTPException, status
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import settings

logger = logging.getLogger(__name__)

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None
_init_error: Optional[str] = None
_tables_ready = False
_last_attempt = 0.0
_RETRY_AFTER_SECONDS = 5

# libpq query parameters not accepted by asyncpg.connect() as URL kwargs
_LIBPQ_ONLY_PARAMS = {
    "sslmode",
    "channel_binding",
    "sslrootcert",
    "sslcert",
    "sslkey",
    "sslpassword",
    "gssencmode",
    "target_session_attrs",
}


def is_configured() -> bool:
    return bool(settings.DATABASE_URL or (settings.DB_HOST and settings.DB_NAME and settings.DB_USER))


def _split_database_url(raw_url: str) -> Tuple[str, Optional[str], dict]:
    """Normalize DATABASE_URL for asyncpg and return (url, hostname, stripped_libpq_params)."""
    url = raw_url.strip()
    if url.startswith("sqlite"):
        return url, None, {}
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]

    parts = urlsplit(url)
    kept_params = []
    libpq_params = {}
    for k, v in parse_qsl(parts.query, keep_blank_values=True):
        if k.lower() in _LIBPQ_ONLY_PARAMS:
            libpq_params[k.lower()] = v
        else:
            kept_params.append((k, v))

    clean_url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept_params), parts.fragment))
    return clean_url, (parts.hostname or "").lower() or None, libpq_params


def _build_url():
    if settings.DATABASE_URL:
        clean_url, _, _ = _split_database_url(settings.DATABASE_URL)
        return clean_url

    # Fallback to individual database settings.
    return URL.create(
        drivername="postgresql+asyncpg",
        username=settings.DB_USER,
        password=settings.DB_PASSWORD,
        host=settings.DB_HOST,
        port=int(settings.DB_PORT),
        database=settings.DB_NAME,
    )


def _connect_args() -> dict:
    # SQLite test URLs do not require PostgreSQL SSL.
    if settings.DATABASE_URL and settings.DATABASE_URL.strip().startswith("sqlite"):
        return {}

    host: Optional[str] = None
    libpq_params: dict = {}
    if settings.DATABASE_URL:
        _, host, libpq_params = _split_database_url(settings.DATABASE_URL)
    elif settings.DB_HOST:
        host = settings.DB_HOST.strip().lower()

    sslmode = (libpq_params.get("sslmode") or "").lower()
    if sslmode == "disable":
        return {}

    connect_args: dict = {}
    # Pooled endpoints (e.g. Neon -pooler / PgBouncer) should avoid prepared statement caching collisions.
    if host and "-pooler" in host:
        connect_args["statement_cache_size"] = 0

    # Use custom CA file only when configured for Aiven (or explicitly specified without a standard cloud URL)
    is_aiven = bool(host and "aivencloud.com" in host)
    use_custom_ca = bool(settings.DB_SSL_CA) and (is_aiven or not settings.DATABASE_URL)
    if use_custom_ca:
        ca_file = Path(settings.DB_SSL_CA)
        if not ca_file.is_absolute():
            ca_file = settings.PROJECT_ROOT / ca_file
        if not ca_file.is_file():
            raise FileNotFoundError(
                f"PostgreSQL CA certificate not found at {ca_file}. "
                "Place ca.pem in the project root or configure DB_SSL_CA."
            )
        connect_args["ssl"] = ssl.create_default_context(cafile=str(ca_file))
        return connect_args

    # Standard TLS verification using system root CAs (works out-of-the-box with Neon)
    connect_args["ssl"] = ssl.create_default_context()
    return connect_args


def get_engine() -> AsyncEngine:
    global _engine, _session_factory
    if _engine is None:
        if not is_configured():
            raise RuntimeError("Database is not configured.")
        url = _build_url()
        kwargs = {"pool_pre_ping": True}
        if str(url).startswith("sqlite"):
            kwargs = {"poolclass": NullPool}  # tests / local file: no connection reuse across event loops
        else:
            kwargs.update(pool_size=5, max_overflow=5, pool_recycle=1800)
        _engine = create_async_engine(url, connect_args=_connect_args(), **kwargs)
        _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


async def init_db() -> None:
    """Create tables if they do not exist. Never stops the app from starting."""
    global _init_error, _tables_ready, _last_attempt
    _last_attempt = time.monotonic()
    if not is_configured():
        _init_error = "Database is not configured (DB_HOST / DB_NAME / DB_USER missing in .env)."
        logger.warning(_init_error + " Accounts are disabled.")
        return
    try:
        from app.db_models import Base

        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        _init_error = None
        _tables_ready = True
        logger.info("Database ready (tables checked).")
    except Exception as exc:  # network, credentials, certificate...
        _init_error = f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}"
        logger.error("Database connection failed: %s", _init_error)


async def dispose_db() -> None:
    global _engine, _session_factory, _tables_ready
    if _engine is not None:
        await _engine.dispose()
    _engine, _session_factory, _tables_ready = None, None, False


def reset_for_tests() -> None:
    """Forget the engine and flags (tests switch to a fresh temporary database)."""
    global _engine, _session_factory, _init_error, _tables_ready, _last_attempt
    _engine, _session_factory, _init_error, _tables_ready, _last_attempt = None, None, None, False, 0.0


async def ensure_ready() -> None:
    """Make sure tables exist; retry a failed start-up connection (at most every few seconds)."""
    if _tables_ready:
        return
    if _init_error and (time.monotonic() - _last_attempt) < _RETRY_AFTER_SECONDS:
        return
    await init_db()


def db_status() -> dict:
    return {"configured": is_configured(), "ready": is_configured() and _init_error is None, "error": _init_error}


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one database session per request."""
    if is_configured():
        await ensure_ready()
    if not is_configured() or _init_error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Accounts are temporarily unavailable (database not connected). Please try again later.",
        )
    get_engine()
    assert _session_factory is not None
    async with _session_factory() as session:
        yield session


@contextlib.asynccontextmanager
async def session_scope():
    """Short-lived session that is always closed (for middleware / helpers outside Depends)."""
    if not is_configured():
        raise RuntimeError("database not configured")
    await ensure_ready()
    if _init_error:
        raise RuntimeError("database not ready")
    get_engine()
    assert _session_factory is not None
    async with _session_factory() as session:
        yield session
