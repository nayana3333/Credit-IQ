"""The README quotes numbers from the training run. Fail when they drift apart."""

import json
import os

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


@pytest.fixture(scope="module")
def results():
    return {name: json.loads(read("backend", "results", f"{name}.json")) for name in ("metrics", "policy", "fairness")}


@pytest.fixture(scope="module")
def docs():
    return {"README": read("README.md"), "MODEL_CARD": read("docs", "MODEL_CARD.md")}


def test_headline_numbers_match_the_results(results, docs):
    m = results["metrics"]
    lr, rf, xgb = (m["models"][k] for k in ("lr", "rf", "xgb"))
    saving = m["comparison"]["cost_saving_vs_0_5"]
    gap = m["comparison"]["cv_cost_rf_minus_lr"]
    low, high = lr["test_auc_ci95"]

    expected = [
        f"{lr['test_auc']:.3f} ({low:.2f} to {high:.2f})",
        f"{rf['test_auc']:.3f}",
        f"{xgb['test_auc']:.3f}",
        f"costs {saving['observed']:.0f} units less than at 50% (95% interval {saving['ci95'][0]:.0f} to {saving['ci95'][1]:.0f})",
        f"-{abs(gap['ci95'][0]):.0f} to {gap['ci95'][1]:.0f}",
    ]
    for text in expected:
        assert text in docs["README"], f"README is out of date: expected {text!r}"


def test_policy_rows_match_the_results(results, docs):
    m = results["metrics"]
    for key in ("lr", "rf", "xgb"):
        at = m["models"][key]["at_policy_threshold"]
        for value in (at["missed_defaults"], at["wrongly_rejected"], f"{at['cost']:.0f}"):
            assert str(value) in docs["README"]
    cutoffs = results["policy"]["thresholds"]
    assert f"{cutoffs['lr']:.0%}" in docs["README"]
    assert f"{cutoffs['lr']:.0%}" in docs["MODEL_CARD"]


def test_fairness_finding_matches_the_results(results, docs):
    groups = results["fairness"]["groups"]["age"]
    ratio = min(group["approval_ratio_vs_highest"] for group in groups.values() if not group["too_small_to_judge"])
    under_25 = groups["under 25"]
    assert ratio == under_25["approval_ratio_vs_highest"]
    assert f"{ratio:.0%}" in docs["README"]
    assert f"{ratio:.0%}" in docs["MODEL_CARD"]
    assert f"{under_25['approval_rate']:.1%}" in docs["MODEL_CARD"]
