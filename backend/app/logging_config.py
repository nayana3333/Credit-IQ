import logging
import time
import uuid

from flask import g, request
from werkzeug.exceptions import HTTPException


def configure_logging(app):
    """Request logging with a request id, plus a safety-net handler for unexpected errors.

    Logs go to stdout: hosts such as Render and Docker already collect the
    container's stdout, and a log file inside the container would be lost on
    every restart. The request id is also returned as the X-Request-ID header,
    so a user-reported failure can be found in the logs.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    app.logger.handlers = [handler]
    app.logger.setLevel(logging.DEBUG if app.debug else logging.INFO)

    @app.before_request
    def _start_request():
        g._request_start_time = time.time()
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]

    @app.after_request
    def _log_request(response):
        duration_ms = (time.time() - g.get("_request_start_time", time.time())) * 1000
        request_id = g.get("request_id", "-")
        response.headers["X-Request-ID"] = request_id
        app.logger.info(
            "%s %s -> %s (%.1fms) rid=%s", request.method, request.path, response.status_code, duration_ms, request_id
        )
        return response

    @app.errorhandler(Exception)
    def _handle_unexpected_error(exc):
        if isinstance(exc, HTTPException):
            return exc
        app.logger.exception(
            "Unhandled exception on %s %s rid=%s", request.method, request.path, g.get("request_id", "-")
        )
        return {"error": "An unexpected error occurred. Please try again."}, 500
