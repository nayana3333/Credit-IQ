import csv
import io
import json

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request
from marshmallow import EXCLUDE, Schema, ValidationError, fields, validate

from ml.bundle import SERVED, ModelsUnavailable, risk_level
from ml.pipeline import MODEL_NAMES
from ml.schema import CATEGORY_CODES, FEATURES, NUMERIC_RANGES, SCORING_FEATURES

from ..extensions import db
from ..models import CreditApplication

ml_bp = Blueprint("ml", __name__)

MAX_BATCH_ROWS = 100
MAX_SIMULATION_POINTS = 20


def get_bundle():
    bundle = current_app.extensions.get("creditiq_bundle")
    if bundle is None:
        raise ModelsUnavailable(current_app.config.get("MODELS_ERROR", "Models are not loaded."))
    return bundle


def _build_schema():
    """Validation built from the same schema the models were trained with.

    Scoring fields are required. The three sensitive fields are optional: they
    are stored for fairness monitoring but never used to score.
    """
    defs = {}
    for feature in FEATURES:
        required = feature in SCORING_FEATURES
        if feature in NUMERIC_RANGES:
            low, high = NUMERIC_RANGES[feature]
            kind = fields.Float if feature == "credit_amount" else fields.Integer
            defs[feature] = kind(required=required, validate=validate.Range(min=low, max=high))
        else:
            defs[feature] = fields.Str(required=required, validate=validate.OneOf(CATEGORY_CODES[feature]))
    return Schema.from_dict(defs)(unknown=EXCLUDE)


APPLICATION_SCHEMA = _build_schema()


def validate_application(data):
    """Return (clean_values, None) or (None, field_errors)."""
    if not isinstance(data, dict):
        return None, {"_schema": ["Send a JSON object with the application fields."]}
    try:
        return APPLICATION_SCHEMA.load(data), None
    except ValidationError as exc:
        return None, exc.messages


def _invalid(errors):
    return jsonify({"error": "Invalid application data.", "field_errors": errors}), 400


def _save_if_authenticated(clean, result):
    """Store the application when the caller is signed in. Returns its id or None."""
    verify_jwt_in_request(optional=True)
    user_id = get_jwt_identity()
    if not user_id:
        return None
    try:
        application = CreditApplication(
            user_id=int(user_id),
            **{name: clean.get(name) for name in FEATURES},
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
        )
        db.session.add(application)
        db.session.commit()
        return application.id
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Could not save application for user %s", user_id)
        return None


def application_payload(item):
    """Flat row for the applications list."""
    return {
        "id": item.id,
        **{name: getattr(item, name) for name in FEATURES},
        "lr_decision": item.lr_decision,
        "lr_good_prob": item.lr_good_prob,
        "lr_bad_prob": item.lr_bad_prob,
        "rf_decision": item.rf_decision,
        "rf_good_prob": item.rf_good_prob,
        "rf_bad_prob": item.rf_bad_prob,
        "final_decision": item.final_decision,
        "consensus": item.consensus,
        "needs_review": not item.consensus,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }


def policy_summary(bundle):
    costs = bundle.policy["cost_matrix"]
    return {
        "champion": bundle.champion,
        "cost_missed_default": costs["approved_but_defaults"],
        "cost_wrong_rejection": costs["rejected_but_would_repay"],
    }


def decision_report(item, bundle):
    """A stored application in the same shape /predict returns, so the UI has one format to read."""
    report = {
        "application_id": item.id,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "champion": bundle.champion,
        "policy": policy_summary(bundle),
        "final_decision": item.final_decision,
        "consensus": item.consensus,
        "needs_review": not item.consensus,
        "input_summary": {name: getattr(item, name) for name in FEATURES if getattr(item, name) is not None},
    }
    for kind in SERVED:
        p_bad = getattr(item, f"{kind}_bad_prob")
        threshold = float(bundle.policy["thresholds"][kind])
        report[kind] = {
            "model_name": MODEL_NAMES[kind],
            "decision": getattr(item, f"{kind}_decision"),
            "bad_probability": p_bad,
            "good_probability": getattr(item, f"{kind}_good_prob"),
            "threshold": round(threshold, 2),
            "risk_level": risk_level(p_bad, threshold),
            "shap_reasons": json.loads(getattr(item, f"{kind}_shap_reasons") or "[]"),
        }
    return report


@ml_bp.post("/predict")
def predict():
    clean, errors = validate_application(request.get_json(silent=True))
    if errors:
        return _invalid(errors)
    bundle = get_bundle()
    result = bundle.score(clean)
    # The what-if simulator scores many variations and must not fill the user's list.
    save = request.args.get("save", "true").lower() != "false"
    result["application_id"] = _save_if_authenticated(clean, result) if save else None
    result["input_summary"] = {name: clean.get(name) for name in FEATURES if name in clean}
    result["policy"] = policy_summary(bundle)
    return jsonify(result)


@ml_bp.get("/metrics")
def metrics():
    return jsonify(get_bundle().metrics)


@ml_bp.get("/fairness")
def fairness():
    return jsonify(get_bundle().fairness)


@ml_bp.get("/business-impact")
def business_impact():
    try:
        cost_fn = float(request.args.get("cost_missed_default", 5))
        cost_fp = float(request.args.get("cost_wrong_rejection", 1))
    except ValueError:
        return jsonify({"error": "Costs must be numbers."}), 400
    if not (0 < cost_fn <= 1000 and 0 < cost_fp <= 1000):
        return jsonify({"error": "Costs must be between 0 and 1000."}), 400
    return jsonify(get_bundle().business_impact(cost_fn, cost_fp))


@ml_bp.post("/simulate")
def simulate():
    """What-if: vary one field across several values and see how default risk moves."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _invalid({"_schema": ["Send a JSON object with the application fields."]})
    vary_field = data.get("vary_field", "credit_amount")
    values = data.get("vary_range") or [1000, 2000, 3000, 4000, 5000, 7500, 10000]
    if vary_field not in SCORING_FEATURES:
        return jsonify({"error": f"vary_field must be one of the scoring fields: {', '.join(SCORING_FEATURES)}."}), 400
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_SIMULATION_POINTS:
        return jsonify({"error": f"vary_range must be a list of 1 to {MAX_SIMULATION_POINTS} values."}), 400

    bundle = get_bundle()
    scenarios = []
    for value in values:
        clean, errors = validate_application({**data, vary_field: value})
        if errors:
            return _invalid(errors)
        result = bundle.score(clean, explain=())
        scenarios.append(
            {
                "field": vary_field,
                "value": clean[vary_field],
                "lr_bad_probability": result["lr"]["bad_probability"],
                "rf_bad_probability": result["rf"]["bad_probability"],
                "final_decision": result["final_decision"],
                "needs_review": result["needs_review"],
            }
        )
    return jsonify(scenarios)


@ml_bp.post("/batch")
def batch():
    upload = request.files.get("file")
    if upload:
        try:
            rows = list(csv.DictReader(io.StringIO(upload.read().decode("utf-8-sig"))))
        except UnicodeDecodeError:
            return jsonify({"error": "The file must be UTF-8 text (a CSV)."}), 400
    else:
        rows = (request.get_json(silent=True) or {}).get("rows", [])

    if not isinstance(rows, list) or not rows:
        return jsonify({"error": "Send a CSV file or a list of rows."}), 400
    if len(rows) > MAX_BATCH_ROWS:
        return jsonify({"error": f"Batch limit is {MAX_BATCH_ROWS} rows."}), 400

    bundle = get_bundle()
    champion = bundle.champion
    results = []
    counts = {"approved": 0, "rejected": 0, "invalid": 0, "agree": 0}
    for index, row in enumerate(rows, 1):
        clean, errors = validate_application(row)
        if errors:
            counts["invalid"] += 1
            results.append({"row": index, "error": "invalid application data", "field_errors": errors})
            continue
        result = bundle.score(clean, explain=(champion,))
        counts[result["final_decision"]] += 1
        counts["agree"] += 1 if result["consensus"] else 0
        reasons = result[champion]["shap_reasons"]
        results.append(
            {
                "row": index,
                "lr_decision": result["lr"]["decision"],
                "lr_bad_probability": result["lr"]["bad_probability"],
                "rf_decision": result["rf"]["decision"],
                "rf_bad_probability": result["rf"]["bad_probability"],
                "final_decision": result["final_decision"],
                "needs_review": result["needs_review"],
                "top_factor": reasons[0]["label"] if reasons else None,
            }
        )

    scored = len(rows) - counts["invalid"]
    return jsonify(
        {
            "summary": {
                "total": len(rows),
                "approved": counts["approved"],
                "rejected": counts["rejected"],
                "invalid": counts["invalid"],
                "needs_review": scored - counts["agree"],
                "agreement_rate": round(counts["agree"] / scored, 4) if scored else 0,
            },
            "results": results,
        }
    )


@ml_bp.get("/applications")
@jwt_required()
def list_applications():
    user_id = int(get_jwt_identity())
    items = CreditApplication.query.filter_by(user_id=user_id).order_by(CreditApplication.created_at.desc()).all()
    return jsonify([application_payload(item) for item in items])


@ml_bp.get("/applications/<int:application_id>")
@jwt_required()
def get_application(application_id):
    user_id = int(get_jwt_identity())
    item = CreditApplication.query.filter_by(id=application_id, user_id=user_id).first_or_404()
    return jsonify(decision_report(item, get_bundle()))
