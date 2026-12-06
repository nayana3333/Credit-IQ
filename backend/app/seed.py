"""Sandbox accounts for visitors.

Each demo sign-in gets its own throwaway account holding sample applications that were
scored by the real models, so visitors never see each other's data and no shared
password exists. Old sandbox accounts are removed automatically.
"""

import json
import secrets
from datetime import timedelta

from werkzeug.security import generate_password_hash

from ml.schema import FEATURES

from .extensions import db
from .models import CreditApplication, User, utcnow

DEMO_DOMAIN = "creditiq.demo"
DEMO_TTL = timedelta(hours=24)

_BASE = {
    "checking_status": "A12",
    "duration": 24,
    "credit_history": "A32",
    "purpose": "A43",
    "credit_amount": 3000,
    "savings_status": "A62",
    "employment": "A73",
    "installment_rate": 2,
    "personal_status": "A93",
    "other_parties": "A101",
    "residence_since": 3,
    "property_magnitude": "A122",
    "age": 35,
    "other_payment_plans": "A143",
    "housing": "A152",
    "existing_credits": 1,
    "job": "A173",
    "num_dependents": 1,
    "own_telephone": "A192",
    "foreign_worker": "A201",
}

# Profiles chosen to span the range: clear approvals, a case where the two models disagree, clear rejections.
DEMO_PROFILES = [
    {
        "checking_status": "A14",
        "duration": 12,
        "credit_amount": 1800,
        "savings_status": "A64",
        "employment": "A75",
        "property_magnitude": "A121",
        "age": 44,
    },
    {
        "checking_status": "A13",
        "duration": 18,
        "credit_amount": 2400,
        "savings_status": "A63",
        "employment": "A74",
        "purpose": "A40",
        "age": 38,
    },
    {
        "checking_status": "A12",
        "duration": 24,
        "credit_amount": 4200,
        "savings_status": "A62",
        "employment": "A73",
        "purpose": "A42",
        "age": 31,
    },
    {
        # Borderline: logistic regression approves, random forest rejects, so it is flagged for review.
        "checking_status": "A13",
        "duration": 18,
        "credit_amount": 1500,
        "savings_status": "A61",
        "employment": "A72",
        "credit_history": "A34",
        "purpose": "A42",
        "age": 29,
    },
    {
        "checking_status": "A11",
        "duration": 36,
        "credit_amount": 7600,
        "savings_status": "A61",
        "employment": "A72",
        "credit_history": "A33",
        "purpose": "A49",
        "age": 27,
        "housing": "A151",
    },
    {
        "checking_status": "A11",
        "duration": 48,
        "credit_amount": 12500,
        "savings_status": "A61",
        "employment": "A71",
        "credit_history": "A31",
        "purpose": "A410",
        "age": 22,
        "housing": "A151",
        "installment_rate": 4,
    },
]


_scored = {}


def _scored_profiles(bundle):
    """Score the sample profiles once per loaded model bundle; every sandbox reuses the result."""
    key = id(bundle)
    if key not in _scored:
        _scored.clear()
        records = [{**_BASE, **overrides} for overrides in DEMO_PROFILES]
        _scored[key] = [(record, bundle.score(record)) for record in records]
    return _scored[key]


def prune_expired_demo_users():
    cutoff = utcnow() - DEMO_TTL
    expired = User.query.filter(User.email.like(f"demo-%@{DEMO_DOMAIN}"), User.created_at < cutoff).all()
    for user in expired:
        CreditApplication.query.filter_by(user_id=user.id).delete()
        db.session.delete(user)
    if expired:
        db.session.commit()


def create_demo_session(bundle):
    """Create a fresh sandbox user with the sample applications and return it."""
    prune_expired_demo_users()
    user = User(
        name="Demo visitor",
        email=f"demo-{secrets.token_hex(5)}@{DEMO_DOMAIN}",
        password_hash=generate_password_hash(secrets.token_urlsafe(32)),
    )
    db.session.add(user)
    db.session.flush()

    scored = _scored_profiles(bundle)
    for index, (record, result) in enumerate(scored):
        db.session.add(
            CreditApplication(
                user_id=user.id,
                **{name: record[name] for name in FEATURES},
                lr_decision=result["lr"]["decision"],
                lr_good_prob=result["lr"]["good_probability"],
                lr_bad_prob=result["lr"]["bad_probability"],
                rf_decision=result["rf"]["decision"],
                rf_good_prob=result["rf"]["good_probability"],
                rf_bad_prob=result["rf"]["bad_probability"],
                final_decision=result["final_decision"],
                consensus=result["consensus"],
                lr_shap_reasons=json.dumps(result["lr"]["shap_reasons"]),
                rf_shap_reasons=json.dumps(result["rf"]["shap_reasons"]),
                created_at=utcnow() - timedelta(days=(len(scored) - index) * 2),
            )
        )
    db.session.commit()
    return user
