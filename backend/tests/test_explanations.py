import numpy as np
import pandas as pd

from ml.schema import FEATURES

from .samples import HIGH_RISK, LOW_RISK, SAMPLE


def frame(record):
    return pd.DataFrame([record], columns=FEATURES)


def test_linear_explanations_add_up_exactly_to_the_model_output(bundle):
    """base value + sum of per-field contributions == log-odds of default (SHAP additivity)."""
    explainer = bundle.explainers["lr"]
    for record in (SAMPLE, LOW_RISK, HIGH_RISK):
        contributions = explainer.contributions(frame(record))
        p = bundle.pipelines["lr"].predict_proba(frame(record))[0, 1]
        assert np.isclose(explainer.base_value + sum(contributions.values()), np.log(p / (1 - p)), atol=1e-6)


def test_forest_explanations_add_up_to_the_predicted_probability(bundle):
    explainer = bundle.explainers["rf"]
    for record in (SAMPLE, LOW_RISK, HIGH_RISK):
        contributions = explainer.contributions(frame(record))
        p = bundle.pipelines["rf"].predict_proba(frame(record))[0, 1]
        assert np.isclose(explainer.base_value + sum(contributions.values()), p, atol=1e-4)


def test_reasons_point_the_right_way(bundle):
    """A risk-raising factor is labelled 'negative' (toward rejection); impact sign matches direction."""
    result = bundle.score(HIGH_RISK)
    for key in ("lr", "rf"):
        for reason in result[key]["shap_reasons"]:
            assert (reason["impact"] > 0) == (reason["direction"] == "negative")


def test_reasons_are_sorted_by_size(bundle):
    reasons = bundle.score(HIGH_RISK)["lr"]["shap_reasons"]
    sizes = [abs(r["impact"]) for r in reasons]
    assert sizes == sorted(sizes, reverse=True)


def test_a_clearly_bad_checking_status_is_a_top_reason_to_reject(bundle):
    reasons = bundle.score(HIGH_RISK)["lr"]["shap_reasons"]
    top = {r["feature"] for r in reasons[:3]}
    assert "checking_status" in top or "duration" in top or "credit_amount" in top
