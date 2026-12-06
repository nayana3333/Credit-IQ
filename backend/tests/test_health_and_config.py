import os

import pytest
from flask_migrate import upgrade

from app import create_app
from app.config import database_uri

from .conftest import TEST_SECRET
from .samples import SAMPLE


def make_app(tmp_path, **extra):
    return create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
            "JWT_SECRET_KEY": TEST_SECRET,
            "SECRET_KEY": TEST_SECRET,
            "RATELIMIT_ENABLED": False,
            **extra,
        }
    )


def test_health_reports_database_and_models(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert body["models"]["loaded"] is True
    assert body["models"]["champion"] in ("lr", "rf")


def test_missing_models_are_reported_loudly_and_never_replaced_by_a_fake_predictor(tmp_path):
    app = make_app(tmp_path, ARTIFACTS_DIR=str(tmp_path / "nothing-here"))
    client = app.test_client()

    health = client.get("/api/v1/health")
    assert health.status_code == 503
    assert health.get_json()["models"]["loaded"] is False
    assert "train_models.py" in health.get_json()["models"]["error"]

    for method, path in [
        ("post", "/api/v1/ml/predict"),
        ("get", "/api/v1/ml/metrics"),
        ("get", "/api/v1/ml/business-impact"),
    ]:
        res = getattr(client, method)(path, json=SAMPLE) if method == "post" else getattr(client, method)(path)
        assert res.status_code == 503, path
        assert "decision" not in res.get_json()


def test_production_refuses_to_start_without_real_secrets(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    monkeypatch.setenv("JWT_SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        create_app()


def test_production_starts_with_strong_secrets(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "a" * 40)
    monkeypatch.setenv("JWT_SECRET_KEY", "b" * 40)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'prod.db'}")
    assert create_app({"RATELIMIT_ENABLED": False}).test_client().get("/api/v1/health").status_code == 200


def test_unwritable_sqlite_folder_falls_back_instead_of_crashing(monkeypatch):
    """The Render outage: DATABASE_URL pointed at /data, which does not exist on the free plan."""
    monkeypatch.setenv("DATABASE_URL", "sqlite:////proc/does-not-exist/creditiq.db")
    uri = database_uri()
    assert uri.startswith("sqlite:///")
    assert "/proc/" not in uri
    folder = os.path.dirname(uri[len("sqlite:///") :])
    assert os.access(folder, os.W_OK)


def test_app_boots_migrates_and_serves_with_an_unwritable_database_path(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:////proc/does-not-exist/creditiq.db")
    app = create_app(
        {"TESTING": True, "RATELIMIT_ENABLED": False, "JWT_SECRET_KEY": TEST_SECRET, "SECRET_KEY": TEST_SECRET}
    )
    with app.app_context():
        upgrade()  # what the container runs before gunicorn
    assert app.test_client().get("/api/v1/health").status_code == 200


def test_postgres_urls_from_hosting_providers_are_normalised(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pw@host:5432/db")
    assert database_uri() == "postgresql://user:pw@host:5432/db"


def test_every_response_carries_a_request_id(client):
    res = client.get("/api/v1/health", headers={"X-Request-ID": "abc123"})
    assert res.headers["X-Request-ID"] == "abc123"
    assert client.get("/api/v1/health").headers["X-Request-ID"]


def test_unexpected_exception_returns_clean_json_not_a_traceback(tmp_path):
    app = make_app(tmp_path, PROPAGATE_EXCEPTIONS=False)

    @app.get("/__boom")
    def boom():
        raise RuntimeError("simulated failure")

    res = app.test_client().get("/__boom")
    assert res.status_code == 500
    assert res.get_json() == {"error": "An unexpected error occurred. Please try again."}


def test_unknown_api_paths_are_404_json_and_not_swallowed(client):
    assert client.get("/api/v1/this-route-does-not-exist").status_code == 404


def test_frontend_is_served_from_the_same_origin_when_built(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>creditiq-app</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    client = make_app(tmp_path, FRONTEND_DIR=str(dist)).test_client()

    assert b"creditiq-app" in client.get("/").data
    assert b"creditiq-app" in client.get("/dashboard").data  # client-side route falls back to index.html
    assert client.get("/assets/app.js").data == b"console.log(1)"
    api_404 = client.get("/api/v1/nope")
    assert api_404.status_code == 404 and api_404.is_json
    assert client.get("/api/v1/health").is_json


def test_static_assets_are_cached_and_the_html_shell_is_not(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>creditiq-app</html>")
    (dist / "assets" / "app-abc123.js").write_text("console.log(1)")
    client = make_app(tmp_path, FRONTEND_DIR=str(dist)).test_client()

    assert "immutable" in client.get("/assets/app-abc123.js").headers["Cache-Control"]
    assert client.get("/").headers["Cache-Control"] == "no-cache"
    assert client.get("/dashboard").headers["Cache-Control"] == "no-cache"


def test_security_headers_are_sent_on_every_response(client):
    res = client.get("/api/v1/health")
    csp = res.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert res.headers["Cache-Control"] == "no-store"  # API responses are never cached
    assert "Strict-Transport-Security" not in res.headers  # only sent in production


def test_hsts_is_sent_in_production(tmp_path):
    res = make_app(tmp_path, ENABLE_HSTS=True).test_client().get("/api/v1/health")
    assert res.headers["Strict-Transport-Security"].startswith("max-age=")


def _limited_app(**extra):
    return create_app(
        {
            "TESTING": True,
            "RATELIMIT_ENABLED": True,
            "RATELIMIT_DEFAULT": "3 per minute",
            "JWT_SECRET_KEY": TEST_SECRET,
            "SECRET_KEY": TEST_SECRET,
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            **extra,
        }
    )


def test_the_default_limit_applies_to_the_api_but_not_to_pages_or_health(tmp_path):
    from app.extensions import limiter

    (tmp_path / "index.html").write_text("<html></html>")
    app = _limited_app(FRONTEND_DIR=str(tmp_path))
    limiter.reset()
    client = app.test_client()
    # Ten page loads and health checks never count.
    for _ in range(10):
        assert client.get("/").status_code == 200
        assert client.get("/some/spa/route").status_code == 200
        assert client.get("/api/v1/health").status_code in (200, 503)
    # API calls do, and the refusal is JSON.
    codes = [client.get("/api/v1").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3:] == [429, 429]
    body = client.get("/api/v1").get_json()
    assert "Too many requests" in body["error"]
    limiter.reset()


def test_behind_a_proxy_each_visitor_gets_their_own_limit():
    from app.extensions import limiter

    client = _limited_app(TRUSTED_PROXY_HOPS=1).test_client()
    limiter.reset()
    one = {"X-Forwarded-For": "203.0.113.5"}
    two = {"X-Forwarded-For": "203.0.113.6"}
    assert [client.get("/api/v1", headers=one).status_code for _ in range(4)] == [200, 200, 200, 429]
    assert client.get("/api/v1", headers=two).status_code == 200  # a different visitor is unaffected
    limiter.reset()
