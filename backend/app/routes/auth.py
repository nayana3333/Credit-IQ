import re

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError, OperationalError
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db, limiter
from ..models import User
from ..seed import create_demo_session
from .ml import get_bundle

auth_bp = Blueprint("auth", __name__)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _user_payload(user):
    return {"id": user.id, "name": user.name, "email": user.email}


def _password_error(password):
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"\d", password):
        return "Password must contain at least one number."
    return None


@auth_bp.errorhandler(429)
def rate_limited(_error):
    return jsonify({"error": "Too many attempts. Please wait a minute and try again.", "status": "rate_limited"}), 429


@auth_bp.post("/register")
@limiter.limit("5 per minute")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or not password:
        return jsonify({"error": "name, email and password are required"}), 400
    if not EMAIL_PATTERN.match(email):
        return jsonify({"error": "enter a valid email address"}), 400
    error = _password_error(password)
    if error:
        return jsonify({"error": error}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email already registered"}), 409

    db.session.add(User(name=name, email=email, password_hash=generate_password_hash(password)))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "email already registered"}), 409
    except OperationalError:
        db.session.rollback()
        current_app.logger.exception("Database unavailable during registration")
        return jsonify({"error": "database is temporarily unavailable. Please try again."}), 503
    return jsonify({"message": "user created"}), 201


@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password")
    if not email or not password:
        return jsonify({"error": "email and password are required"}), 400

    user = User.query.filter_by(email=email).first()
    # One message for "no such user" and "wrong password" so the response does not reveal which emails exist.
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "invalid credentials"}), 401
    return jsonify({"access_token": create_access_token(identity=str(user.id)), "user": _user_payload(user)})


@auth_bp.post("/demo")
@limiter.limit("20 per hour")
def demo_login():
    """Sign in to a private sandbox account holding sample applications scored by the real models."""
    user = create_demo_session(get_bundle())
    return jsonify({"access_token": create_access_token(identity=str(user.id)), "user": _user_payload(user)})


@auth_bp.get("/profile")
@jwt_required()
def profile():
    user = db.get_or_404(User, int(get_jwt_identity()))
    return jsonify(_user_payload(user))
