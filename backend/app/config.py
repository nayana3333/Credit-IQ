import logging
import os
import tempfile
from datetime import timedelta

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(BASE_DIR, ".env"))

log = logging.getLogger(__name__)

DEV_SECRET = "dev-only-secret-change-before-deploying-anywhere"  # noqa: S105 - development default only; production refuses to start without real secrets
MIN_SECRET_LENGTH = 32


def environment():
    return (os.getenv("APP_ENV") or os.getenv("FLASK_ENV") or "development").lower()


def is_production():
    return environment() in {"production", "prod"}


def database_uri():
    """Resolve DATABASE_URL, falling back safely when a SQLite folder is not writable.

    A SQLite path whose folder cannot be created (for example /data on a host
    with no persistent disk) used to crash the container at startup. Here it
    falls back to the system temp folder and says so in the log, so the app
    still starts. Data in that case lasts only until the next restart.
    """
    url = os.getenv("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if not url:
        url = "sqlite:///" + os.path.join(BASE_DIR, "instance", "creditiq.db")
    if not url.startswith("sqlite:///") or url in {"sqlite:///", "sqlite:///:memory:"}:
        return url

    raw = url[len("sqlite:///") :]
    path = raw if os.path.isabs(raw) else os.path.join(BASE_DIR, raw)
    folder = os.path.dirname(path)
    try:
        os.makedirs(folder, exist_ok=True)
        if not os.access(folder, os.W_OK):
            raise PermissionError(folder)
    except OSError as exc:
        fallback = os.path.join(tempfile.gettempdir(), "creditiq.db")
        log.warning(
            "Cannot use SQLite folder %s (%s). Falling back to %s; data will not survive a restart.",
            folder,
            exc,
            fallback,
        )
        path = fallback
    return "sqlite:///" + path


def _secret(name):
    value = os.getenv(name, "")
    if is_production() and len(value) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            f"{name} must be set to a random value of at least {MIN_SECRET_LENGTH} characters when APP_ENV=production."
        )
    return value or DEV_SECRET


def _int(name, default):
    try:
        return max(0, int(os.getenv(name, default)))
    except ValueError:
        return default


def build_config():
    """Read configuration from the environment at app creation time (not at import)."""
    return {
        # Per client address, API calls only. Sign-in, demo and advisor have stricter limits of their own.
        "RATELIMIT_DEFAULT": os.getenv("RATELIMIT_DEFAULT", "400 per hour;2000 per day"),
        # How many reverse proxies sit in front of the app. Needed so the limiter sees each visitor's
        # address instead of the proxy's. 0 means "no proxy" (local development).
        "TRUSTED_PROXY_HOPS": _int("TRUSTED_PROXY_HOPS", 1 if is_production() else 0),
        "SECRET_KEY": _secret("SECRET_KEY"),
        "JWT_SECRET_KEY": _secret("JWT_SECRET_KEY"),
        "JWT_ACCESS_TOKEN_EXPIRES": timedelta(hours=1),
        "SQLALCHEMY_DATABASE_URI": database_uri(),
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "MAX_CONTENT_LENGTH": 1024 * 1024,  # 1 MB: enough for a 100-row CSV, small enough to refuse abuse
        "CORS_ORIGINS": [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()],
        "ARTIFACTS_DIR": os.getenv("CREDITIQ_ARTIFACTS_DIR") or None,
        "FRONTEND_DIR": os.getenv("FRONTEND_DIR") or os.path.join(BASE_DIR, "static"),
    }
