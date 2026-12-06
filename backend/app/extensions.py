from flask import request
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
jwt = JWTManager()
migrate = Migrate()


def _not_an_api_call():
    """The default limit protects the API. Page and script files, and the health check, are never counted."""
    return not request.path.startswith("/api/") or request.path == "/api/v1/health"


# The default limits come from the RATELIMIT_DEFAULT setting (see config.py). Counters are
# in memory and per process: the Docker image runs one gunicorn process (several threads), so
# they are exact; with more processes, point storage_uri at a shared store such as Redis.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits_exempt_when=_not_an_api_call,
    storage_uri="memory://",
)
