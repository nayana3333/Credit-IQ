import os
import tempfile

import pytest

from app import create_app
from app.extensions import db as _db

TEST_SECRET = "test-secret-key-that-is-long-enough-for-hmac-sha256"


@pytest.fixture(autouse=True)
def _close_every_database_connection():
    """Tests that build their own app never tear it down; close what they opened."""
    yield
    for engines in list(_db._app_engines.values()):
        for engine in engines.values():
            engine.dispose()


@pytest.fixture
def app():
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "JWT_SECRET_KEY": TEST_SECRET,
            "SECRET_KEY": TEST_SECRET,
            "RATELIMIT_ENABLED": False,
        }
    )
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()
        _db.engine.dispose()
    os.unlink(db_path)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def bundle(app):
    return app.extensions["creditiq_bundle"]


def _sign_in(client, email):
    client.post("/api/v1/auth/register", json={"name": "Test User", "email": email, "password": "testpass123"})
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "testpass123"})
    return {"Authorization": f"Bearer {res.get_json()['access_token']}"}


@pytest.fixture
def auth_headers(client):
    return _sign_in(client, "testuser@example.com")


@pytest.fixture
def other_headers(client):
    return _sign_in(client, "someone.else@example.com")
