import numpy as np
import pytest

from ml import policy


def test_outcome_counts_and_cost_by_hand():
    y = np.array([1, 1, 0, 0, 0, 1])
    p = np.array([0.9, 0.2, 0.4, 0.1, 0.6, 0.5])
    tp, fp, fn, tn = policy.outcome_counts(y, p, 0.5)
    # rejected: p >= 0.5 -> rows 0 (default), 4 (good), 5 (default)
    assert (tp, fp, fn, tn) == (2, 1, 1, 2)
    assert policy.total_cost(y, p, 0.5) == 5 * 1 + 1 * 1
    assert policy.total_cost(y, p, 0.5, cost_fn=10, cost_fp=2) == 10 * 1 + 2 * 1


def test_optimal_threshold_is_the_cheapest_on_the_grid():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 400)
    p = np.clip(0.5 * y + rng.normal(0.25, 0.2, 400), 0, 1)
    best = policy.optimal_threshold(y, p)
    best_cost = policy.total_cost(y, p, best)
    assert all(best_cost <= policy.total_cost(y, p, float(t)) for t in policy.THRESHOLD_GRID)


def test_expensive_missed_defaults_push_the_cutoff_down():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 600)
    p = np.clip(0.4 * y + rng.normal(0.3, 0.2, 600), 0, 1)
    cautious = policy.optimal_threshold(y, p, cost_fn=10, cost_fp=1)
    even = policy.optimal_threshold(y, p, cost_fn=1, cost_fp=1)
    assert cautious < even


def test_perfectly_calibrated_model_matches_the_textbook_cutoff():
    """For calibrated probabilities the cost-optimal cut-off is c_fp / (c_fp + c_fn) = 1/6."""
    rng = np.random.default_rng(2)
    p = rng.uniform(0, 1, 60000)
    y = (rng.uniform(0, 1, 60000) < p).astype(int)
    assert policy.optimal_threshold(y, p) == pytest.approx(1 / 6, abs=0.04)


def test_curve_approval_rate_rises_with_the_threshold():
    rng = np.random.default_rng(3)
    p = rng.uniform(0, 1, 500)
    y = (rng.uniform(0, 1, 500) < p).astype(int)
    rows = policy.curve(y, p)
    rates = [r["approval_rate"] for r in rows]
    assert rates == sorted(rates)
    assert rows[0]["threshold"] < rows[-1]["threshold"]


def test_decide():
    assert policy.decide(0.30, 0.22) == "rejected"
    assert policy.decide(0.22, 0.22) == "rejected"  # at the cut-off counts as rejected
    assert policy.decide(0.10, 0.22) == "approved"
