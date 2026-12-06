from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..models import CreditApplication
from .ml import get_bundle

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("")
@jwt_required()
def get_dashboard():
    user_id = int(get_jwt_identity())
    applications = (
        CreditApplication.query.filter_by(user_id=user_id).order_by(CreditApplication.created_at.desc()).all()
    )
    total = len(applications)
    approved = sum(1 for a in applications if a.final_decision == "approved")
    rejected = sum(1 for a in applications if a.final_decision == "rejected")
    review = sum(1 for a in applications if not a.consensus)

    bundle = get_bundle()
    champion = bundle.champion
    champion_metrics = bundle.metrics["models"][champion]

    recent = [
        {
            "id": a.id,
            "amount": a.credit_amount,
            "purpose": a.purpose,
            "date": a.created_at.isoformat(),
            "status": a.final_decision,
            "lr_bad_prob": a.lr_bad_prob,
            "rf_bad_prob": a.rf_bad_prob,
            "needs_review": not a.consensus,
        }
        for a in applications[:5]
    ]
    return jsonify(
        {
            "total_applications": total,
            "approved": approved,
            "rejected": rejected,
            "needs_review": review,
            "approval_rate": round(approved / total, 4) if total else 0,
            "champion": champion,
            "champion_name": champion_metrics["name"],
            "model_test_auc": champion_metrics["test_auc"],
            "recent_applications": recent,
            "latest_application": recent[0] if recent else None,
        }
    )
