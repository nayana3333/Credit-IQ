import os

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix

from ml.bundle import ModelBundle, ModelsUnavailable

from .config import build_config, is_production
from .extensions import db, jwt, limiter, migrate
from .logging_config import configure_logging
from .routes.assistant import assistant_bp
from .routes.auth import auth_bp
from .routes.dashboard import dashboard_bp
from .routes.ml import ml_bp

MIGRATIONS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "migrations"))

# The built React app has no inline scripts, so scripts can be locked to this origin.
# Styles allow inline because recharts and the layout set style attributes at runtime.
CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)


def create_app(test_config=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(build_config())
    if test_config:
        app.config.update(test_config)

    hops = app.config.get("TRUSTED_PROXY_HOPS", 0)
    if hops:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops)

    configure_logging(app)
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})
    db.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)
    migrate.init_app(app, db, directory=MIGRATIONS_DIR)

    # Load the trained models once. If they are missing the app still starts (so
    # `flask db upgrade` works on a fresh checkout), but every scoring endpoint
    # answers 503 and /health reports it. There is no made-up fallback predictor.
    try:
        bundle = ModelBundle.load(app.config.get("ARTIFACTS_DIR"))
        app.logger.info("Models loaded: champion=%s", bundle.champion)
    except ModelsUnavailable as exc:
        bundle = None
        app.logger.error("Models unavailable: %s", exc)
        app.config["MODELS_ERROR"] = str(exc)
    app.extensions["creditiq_bundle"] = bundle

    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(ml_bp, url_prefix="/api/v1/ml")
    app.register_blueprint(assistant_bp, url_prefix="/api/v1/assistant")
    app.register_blueprint(dashboard_bp, url_prefix="/api/v1/dashboard")

    @app.errorhandler(429)
    def _too_many_requests(_error):
        return jsonify({"error": "Too many requests. Please slow down and try again in a few minutes."}), 429

    @app.errorhandler(ModelsUnavailable)
    def _models_unavailable(exc):
        return jsonify({"error": "Scoring is temporarily unavailable.", "detail": str(exc)}), 503

    @app.get("/api/v1/health")
    @limiter.exempt
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            database_ok = True
        except Exception:
            database_ok = False
        models_ok = bundle is not None
        body = {
            "status": "ok" if (database_ok and models_ok) else "degraded",
            "database": database_ok,
            "models": {
                "loaded": models_ok,
                "champion": bundle.champion if bundle else None,
                "scikit_learn": bundle.meta.get("scikit_learn") if bundle else None,
            },
        }
        if not models_ok:
            body["models"]["error"] = app.config.get("MODELS_ERROR")
        return body, (200 if body["status"] == "ok" else 503)

    @app.get("/api/v1")
    def api_index():
        return {
            "service": "creditiq-api",
            "version": "v1",
            "health": "/api/v1/health",
            "docs": "https://github.com/nayana3333/Credit-IQ#api",
        }

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        if app.config.get("ENABLE_HSTS", is_production()):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    frontend = app.config.get("FRONTEND_DIR")
    if frontend and os.path.isfile(os.path.join(frontend, "index.html")):
        # Single-container deployment: the same service serves the built React app,
        # so the API and the UI share one origin and need no URL configuration.
        @app.get("/", defaults={"path": ""})
        @app.get("/<path:path>")
        def spa(path):
            if path.startswith("api/"):
                return jsonify({"error": "Not found"}), 404
            candidate = os.path.join(frontend, path)
            if path and os.path.isfile(candidate):
                response = send_from_directory(frontend, path)
                if path.startswith("assets/"):
                    # File names carry a content hash, so they never change and can be cached for a year.
                    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                return response
            response = send_from_directory(frontend, "index.html")
            response.headers["Cache-Control"] = "no-cache"  # always pick up the newest build
            return response
    else:

        @app.get("/")
        def index():
            return {"message": "CreditIQ API is running", "health": "/api/v1/health"}

    return app
