"""Cost-based decision policy.

A credit model outputs a probability of default. Turning that into
approve/reject needs a cut-off, and the right cut-off depends on what each
kind of mistake costs. The UCI German Credit documentation gives a cost
matrix: approving someone who then defaults costs 5, rejecting someone who
would have repaid costs 1. Those defaults are used here and can be overridden
by the caller (a real lender would use its own numbers).
"""

import numpy as np

# UCI Statlog (German Credit Data) documentation: classing a bad customer as
# good costs 5, classing a good customer as bad costs 1.
DEFAULT_COST_FN = 5.0  # approved an applicant who defaults
DEFAULT_COST_FP = 1.0  # rejected an applicant who would have repaid

THRESHOLD_GRID = np.round(np.arange(0.05, 0.96, 0.01), 2)


def outcome_counts(y_true, p_bad, threshold):
    """Counts at a cut-off. 'Bad' is the positive class: reject if p_bad >= threshold."""
    y = np.asarray(y_true).astype(int)
    reject = np.asarray(p_bad) >= threshold
    tp = int(np.sum(reject & (y == 1)))  # defaulters correctly rejected
    fp = int(np.sum(reject & (y == 0)))  # good customers wrongly rejected
    fn = int(np.sum(~reject & (y == 1)))  # defaulters wrongly approved
    tn = int(np.sum(~reject & (y == 0)))  # good customers correctly approved
    return tp, fp, fn, tn


def total_cost(y_true, p_bad, threshold, cost_fn=DEFAULT_COST_FN, cost_fp=DEFAULT_COST_FP):
    _, fp, fn, _ = outcome_counts(y_true, p_bad, threshold)
    return float(cost_fn * fn + cost_fp * fp)


def curve(y_true, p_bad, cost_fn=DEFAULT_COST_FN, cost_fp=DEFAULT_COST_FP, thresholds=THRESHOLD_GRID):
    rows = []
    n = len(y_true)
    for t in thresholds:
        tp, fp, fn, tn = outcome_counts(y_true, p_bad, float(t))
        rows.append(
            {
                "threshold": float(t),
                "approval_rate": round((fn + tn) / n, 4),
                "defaults_caught": round(tp / (tp + fn), 4) if (tp + fn) else 0.0,
                "missed_defaults": fn,
                "wrongly_rejected": fp,
                "cost": float(cost_fn * fn + cost_fp * fp),
            }
        )
    return rows


def optimal_threshold(y_true, p_bad, cost_fn=DEFAULT_COST_FN, cost_fp=DEFAULT_COST_FP, thresholds=THRESHOLD_GRID):
    """Cut-off with the lowest total cost. Ties resolve to the middle of the tied range."""
    costs = np.array([total_cost(y_true, p_bad, float(t), cost_fn, cost_fp) for t in thresholds])
    tied = np.flatnonzero(np.isclose(costs, costs.min()))
    return float(thresholds[tied[len(tied) // 2]])


def decide(p_bad, threshold):
    return "rejected" if p_bad >= threshold else "approved"
