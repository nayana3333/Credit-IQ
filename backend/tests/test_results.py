"""Checks on the committed evaluation results and the model bundle that serves them."""

import hashlib
import json
import os

import pytest

from ml import policy
from ml.schema import SENSITIVE_FEATURES

BACKEND = os.path.join(os.path.dirname(__file__), "..")


def load(name):
    with open(os.path.join(BACKEND, "results", name), encoding="utf-8") as handle:
        return json.load(handle)


@pytest.fixture(scope="module")
def metrics():
    return load("metrics.json")


def test_results_describe_the_training_data_on_disk(metrics):
    with open(os.path.join(BACKEND, "data", "german_credit_data.csv"), "rb") as handle:
        assert hashlib.sha256(handle.read()).hexdigest() == metrics["dataset"]["sha256"]
    assert metrics["dataset"]["rows"] == 1000
    assert metrics["dataset"]["train_rows"] + metrics["dataset"]["test_rows"] == 1000


def test_served_bundle_matches_the_committed_results(metrics, bundle):
    # Tolerance, not equality: another machine may differ in the last floating-point digits.
    assert bundle.metrics["models"]["lr"]["test_auc"] == pytest.approx(metrics["models"]["lr"]["test_auc"], abs=0.002)
    committed = load("policy.json")
    assert bundle.policy["champion"] == committed["champion"]
    for key, threshold in committed["thresholds"].items():
        assert bundle.policy["thresholds"][key] == pytest.approx(threshold, abs=0.005)


def test_every_model_clears_a_sensible_quality_floor(metrics):
    for key, model in metrics["models"].items():
        assert model["test_auc"] > 0.70, key
        assert model["cv_auc"] > 0.70, key
        assert 0 < model["brier"] < 0.25, f"{key}: worse than a coin flip on probability quality"


def test_policy_threshold_beats_the_naive_half_cutoff(metrics):
    saving = metrics["comparison"]["cost_saving_vs_0_5"]
    assert saving["observed"] > 0
    assert saving["ci95"][0] > 0, "the saving should be distinguishable from noise"
    for key in ("lr", "rf"):
        model = metrics["models"][key]
        assert model["at_policy_threshold"]["cost"] < model["at_0_5"]["cost"]


def test_thresholds_are_the_cheapest_on_the_training_predictions(bundle):
    ev = bundle.evaluation
    for key in ("lr", "rf"):
        chosen = bundle.policy["thresholds"][key]
        chosen_cost = policy.total_cost(ev["y_train"], ev["oof"][key], chosen)
        for t in policy.THRESHOLD_GRID:
            assert chosen_cost <= policy.total_cost(ev["y_train"], ev["oof"][key], float(t)) + 1e-9


def test_champion_rule_is_applied_as_documented(metrics):
    comparison = metrics["comparison"]
    rf_minus_lr = comparison["cv_cost_rf_minus_lr"]["ci95"]
    expected = "rf" if rf_minus_lr[1] < 0 else "lr"
    assert comparison["champion"] == expected
    assert metrics["policy"]["champion"] == expected


def test_xgboost_is_reported_but_never_served(metrics, bundle):
    assert "xgb" in metrics["models"]
    assert metrics["models"]["xgb"]["served"] is False
    assert set(bundle.pipelines) == {"lr", "rf"}


def test_calibration_and_roc_are_present_for_every_model(metrics):
    for key, model in metrics["models"].items():
        assert len(model["calibration"]["prob_true"]) >= 3, key
        assert len(model["roc"]["fpr"]) == len(model["roc"]["tpr"]) > 5, key


def test_fairness_report_shape_and_the_cost_of_excluding_sensitive_features():
    fairness = load("fairness.json")
    assert fairness["excluded_from_model"] == SENSITIVE_FEATURES
    assert set(fairness["groups"]) == {"sex (from personal_status)", "age", "foreign worker"}
    for kind, row in fairness["price_of_excluding_sensitive_features"].items():
        with_cost = row["with_sensitive"]["cv_cost"]
        without_cost = row["without_sensitive"]["cv_cost"]
        # "No measurable price": within 5% of the cost with the attributes included.
        assert without_cost <= with_cost * 1.05, kind


def test_small_groups_are_never_the_reference_for_the_approval_ratio():
    fairness = load("fairness.json")
    for attribute, groups in fairness["groups"].items():
        large = {g: s for g, s in groups.items() if s["applicants"] >= 50}
        assert large, attribute
        best = max(s["approval_rate"] for s in large.values())
        for group, stats in groups.items():
            if stats["applicants"] < 50:
                assert stats["too_small_to_judge"] and stats["approval_ratio_vs_highest"] is None, (attribute, group)
            else:
                assert stats["approval_ratio_vs_highest"] == pytest.approx(stats["approval_rate"] / best, abs=1e-3)


def test_the_confidence_interval_of_each_auc_contains_the_estimate(metrics):
    for key, model in metrics["models"].items():
        low, high = model["test_auc_ci95"]
        assert low <= model["test_auc"] <= high, key


def test_importance_is_reported_for_served_models(metrics):
    for key in ("lr", "rf"):
        importance = metrics["models"][key]["importance"]
        assert importance
        assert set(importance).isdisjoint(SENSITIVE_FEATURES)
        assert all(value >= 0 for value in importance.values())
