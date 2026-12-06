"""Load the trained bundle and score applications. No Flask in here."""

import os

import joblib
import numpy as np
import pandas as pd
import sklearn

from . import policy as policy_lib
from .explain import Explainer, top_reasons
from .pipeline import MODEL_NAMES
from .schema import FEATURE_DEFAULTS, FEATURES

BUNDLE_NAME = "creditiq_bundle.joblib"
SERVED = ["lr", "rf"]
CHART_THRESHOLDS = [round(float(t), 2) for t in np.arange(0.05, 0.96, 0.05)]


class ModelsUnavailable(RuntimeError):
    """The trained models could not be loaded. Never replaced by a made-up fallback."""


def default_artifacts_dir():
    backend = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    return os.environ.get("CREDITIQ_ARTIFACTS_DIR", os.path.join(backend, "artifacts"))


def risk_level(p_bad, threshold):
    if p_bad >= threshold:
        return "high"
    if p_bad >= 0.5 * threshold:
        return "moderate"
    return "low"


class ModelBundle:
    def __init__(self, data):
        self.pipelines = data["pipelines"]
        self.policy = data["policy"]
        self.metrics = data["metrics"]
        self.fairness = data["fairness"]
        self.evaluation = data["evaluation"]
        self.meta = data["meta"]
        self.explainers = {k: Explainer(self.pipelines[k], k, data["background"]) for k in SERVED}

    @classmethod
    def load(cls, directory=None):
        path = os.path.join(directory or default_artifacts_dir(), BUNDLE_NAME)
        if not os.path.exists(path):
            raise ModelsUnavailable(f"Model bundle not found at {path}. Run: python train_models.py")
        data = joblib.load(path)
        trained_with = data["meta"].get("scikit_learn")
        if trained_with != sklearn.__version__:
            raise ModelsUnavailable(
                f"Model bundle was trained with scikit-learn {trained_with} but {sklearn.__version__} is installed. "
                "Retrain with python train_models.py."
            )
        return cls(data)

    @property
    def champion(self):
        return self.policy["champion"]

    def _frame(self, record):
        row = {name: record.get(name, FEATURE_DEFAULTS[name]) for name in FEATURES}
        return pd.DataFrame([row], columns=FEATURES)

    def score(self, record, explain=SERVED):
        """Score one application with both served models. `record` must already be validated.

        `explain` lists the models to compute SHAP reasons for; SHAP is the slow part,
        so bulk callers (batch, what-if sweeps) ask for fewer or none.
        """
        frame = self._frame(record)
        results = {}
        for kind in SERVED:
            p_bad = float(self.pipelines[kind].predict_proba(frame)[0, 1])
            threshold = float(self.policy["thresholds"][kind])
            results[kind] = {
                "model_name": MODEL_NAMES[kind],
                "decision": policy_lib.decide(p_bad, threshold),
                "bad_probability": round(p_bad, 4),
                "good_probability": round(1 - p_bad, 4),
                "threshold": round(threshold, 2),
                "risk_level": risk_level(p_bad, threshold),
                "shap_reasons": top_reasons(self.explainers[kind].contributions(frame)) if kind in explain else [],
            }
        champion = self.champion
        consensus = results["lr"]["decision"] == results["rf"]["decision"]
        return {
            **results,
            "champion": champion,
            "final_decision": results[champion]["decision"],
            "consensus": consensus,
            "needs_review": not consensus,
        }

    def business_impact(self, cost_fn, cost_fp):
        """Cost curves on the held-out test rows; cut-off re-picked on training rows for the given costs."""
        ev = self.evaluation
        y_train, y_test = ev["y_train"], ev["y_test"]
        models = {}
        for kind in SERVED:
            best = policy_lib.optimal_threshold(y_train, ev["oof"][kind], cost_fn, cost_fp)
            p_test = ev["test"][kind]
            thresholds = sorted(set(CHART_THRESHOLDS + [best]))
            models[kind] = {
                "model_name": MODEL_NAMES[kind],
                "optimal_threshold": best,
                "curve": policy_lib.curve(y_test, p_test, cost_fn, cost_fp, thresholds),
                "at_optimal": policy_lib.curve(y_test, p_test, cost_fn, cost_fp, [best])[0],
                "at_0_5": policy_lib.curve(y_test, p_test, cost_fn, cost_fp, [0.5])[0],
            }
        return {
            "assumptions": {
                "cost_missed_default": cost_fn,
                "cost_wrong_rejection": cost_fp,
                "default_source": "UCI German Credit documentation: 5 for approving a defaulter, 1 for rejecting a good customer",
                "unit": "cost units; multiply by your own loss per unit to get money",
            },
            "champion": self.champion,
            "test_rows": int(len(y_test)),
            "test_defaults": int(np.sum(y_test)),
            "models": models,
        }
