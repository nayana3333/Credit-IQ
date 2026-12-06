"""Train, evaluate and package the CreditIQ models.

Run through the CLI wrapper:  python train_models.py

What this does, in order:
  1. Split the data once (80/20, stratified, fixed seed). The 200 test rows are
     not touched until the very end.
  2. Tune each model with 5-fold cross-validation on the 800 training rows.
     Preprocessing sits inside the pipeline, so nothing leaks between folds.
  3. Get out-of-fold probabilities on the training rows and pick each model's
     approve/reject cut-off by minimising expected cost (policy.py).
  4. Report the test-set outcome at that cut-off, with bootstrap intervals.
  5. Pick the champion model, run a group fairness audit, and measure what it
     costs to keep sensitive attributes out of the model.
  6. Write the model bundle (not committed) and the results JSON (committed).
"""

import hashlib
import json
import os
import platform
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd
import shap
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split

from . import policy
from .bundle import BUNDLE_NAME, SERVED
from .explain import Explainer
from .pipeline import MODEL_NAMES, PARAM_GRIDS, RANDOM_STATE, make_pipeline
from .schema import FEATURES, SENSITIVE_FEATURES

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_PATH = os.path.join(BACKEND_DIR, "data", "german_credit_data.csv")

BOOTSTRAPS = 2000


def artifacts_dir():
    return os.environ.get("CREDITIQ_ARTIFACTS_DIR", os.path.join(BACKEND_DIR, "artifacts"))


def results_dir():
    return os.environ.get("CREDITIQ_RESULTS_DIR", os.path.join(BACKEND_DIR, "results"))


def load_data(path=DATA_PATH):
    """Read the UCI German Credit data. Fails loudly if it is missing: there is no synthetic fallback."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Training data not found at {path}")
    with open(path, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    frame = pd.read_csv(path)
    y = (frame["target"] == 2).astype(int)  # UCI codes bad credit as 2; here 1 = default
    return frame[FEATURES].copy(), y, digest


def _r(value, digits=4):
    return round(float(value), digits)


def _clean(obj):
    """Round floats and convert numpy types so the JSON is stable across machines."""
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        return round(float(obj), 4)
    return obj


def _bootstrap(rng, n, statistic, reps=BOOTSTRAPS):
    """95% percentile interval of `statistic(row_indices)` over resampled test rows."""
    values = []
    for _ in range(reps):
        value = statistic(rng.integers(0, n, n))
        if value is not None:
            values.append(value)
    values = np.asarray(values)
    return [_r(np.percentile(values, 2.5)), _r(np.percentile(values, 97.5))]


def _outcome_block(y, p, threshold):
    tp, fp, fn, tn = policy.outcome_counts(y, p, threshold)
    n = len(y)
    return {
        "threshold": _r(threshold, 2),
        "accuracy": _r((tp + tn) / n),
        "precision": _r(tp / (tp + fp)) if (tp + fp) else 0.0,
        "recall": _r(tp / (tp + fn)) if (tp + fn) else 0.0,
        "approval_rate": _r((fn + tn) / n),
        "missed_defaults": fn,
        "wrongly_rejected": fp,
        "cost": float(policy.DEFAULT_COST_FN * fn + policy.DEFAULT_COST_FP * fp),
        "confusion_matrix": [[tn, fp], [fn, tp]],
    }


def _tune(kind, X, y, cv, exclude):
    search = GridSearchCV(make_pipeline(kind, exclude), PARAM_GRIDS[kind], cv=cv, scoring="roc_auc", n_jobs=1)
    search.fit(X, y)
    return search


def _oof(estimator, X, y, cv):
    return cross_val_predict(clone(estimator), X, y, cv=cv, method="predict_proba")[:, 1]


MIN_GROUP_SIZE = 50  # below this a group is too small for a rate comparison to mean much


def _fairness(y_all, groups, p_all, threshold):
    """Outcomes by group on cross-validated predictions (no row is scored by a model that saw it).

    approval_ratio_vs_highest compares each group with the best-treated group that has at least
    MIN_GROUP_SIZE applicants, so a handful of people cannot set the reference.
    """
    report = {}
    for name, labels in groups.items():
        rows = {}
        for label in sorted(set(labels)):
            mask = np.asarray(labels) == label
            y, p = y_all[mask], p_all[mask]
            tp, fp, fn, tn = policy.outcome_counts(y, p, threshold)
            approved = fn + tn
            rows[label] = {
                "applicants": int(mask.sum()),
                "approval_rate": _r(approved / mask.sum()),
                "default_rate_among_approved": _r(fn / approved) if approved else None,
                "good_customers_approved": _r(tn / (tn + fp)) if (tn + fp) else None,
            }
        large = [r["approval_rate"] for r in rows.values() if r["applicants"] >= MIN_GROUP_SIZE]
        top = max(large) if large else None
        for r in rows.values():
            small = r["applicants"] < MIN_GROUP_SIZE
            r["too_small_to_judge"] = small
            r["approval_ratio_vs_highest"] = None if small or not top else _r(r["approval_rate"] / top)
        report[name] = rows
    return report


def run(artifacts_path=None, results_path=None, verbose=True):
    artifacts_path = artifacts_path or artifacts_dir()
    results_path = results_path or results_dir()
    os.makedirs(artifacts_path, exist_ok=True)
    os.makedirs(results_path, exist_ok=True)
    say = print if verbose else (lambda *a, **k: None)

    X, y, digest = load_data()
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE)
    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    rng = np.random.default_rng(RANDOM_STATE)
    y_tr_a, y_te_a = y_tr.to_numpy(), y_te.to_numpy()

    # ---- models the service uses: sensitive attributes are never inputs -------------
    fitted, oof, test_p, thresholds, search_by_kind = {}, {}, {}, {}, {}
    for kind in ["lr", "rf", "xgb"]:
        say(f"tuning {MODEL_NAMES[kind]} ...")
        search = _tune(kind, X_tr, y_tr, cv, exclude=SENSITIVE_FEATURES)
        best = search.best_estimator_
        fitted[kind] = best
        search_by_kind[kind] = search
        oof[kind] = _oof(best, X_tr, y_tr, cv)
        thresholds[kind] = policy.optimal_threshold(y_tr_a, oof[kind])
        test_p[kind] = best.predict_proba(X_te)[:, 1]

    # ---- champion: the simple model, unless a complex one is clearly cheaper -------
    # Compare cross-validated cost on the same 800 training rows, each model at
    # its own cut-off. "Clearly" means the 95% paired-bootstrap interval of
    # (complex cost - simple cost) lies entirely below zero.
    cv_cost = {k: policy.total_cost(y_tr_a, oof[k], thresholds[k]) for k in ["lr", "rf", "xgb"]}

    def oof_cost_diff(a, b):
        """cost(a) - cost(b), observed and 95% interval, bootstrapped over training rows."""

        def stat(idx):
            return policy.total_cost(y_tr_a[idx], oof[a][idx], thresholds[a]) - policy.total_cost(
                y_tr_a[idx], oof[b][idx], thresholds[b]
            )

        return {"observed": float(cv_cost[a] - cv_cost[b]), "ci95": _bootstrap(rng, len(y_tr_a), stat)}

    rf_vs_lr = oof_cost_diff("rf", "lr")
    champion = "rf" if rf_vs_lr["ci95"][1] < 0 else "lr"
    challenger = "lr" if champion == "rf" else "rf"
    xgb_vs_champion = oof_cost_diff("xgb", champion)

    # ---- explanations: background sample + global importance ------------------------
    background = X_tr.sample(100, random_state=RANDOM_STATE)
    explainers = {k: Explainer(fitted[k], k, background) for k in SERVED}
    importance = {k: explainers[k].mean_abs(X_te) for k in SERVED}

    # ---- per-model metrics on the held-out test set ---------------------------------
    models = {}
    n_te = len(y_te_a)
    for kind in ["lr", "rf", "xgb"]:
        p, t = test_p[kind], thresholds[kind]
        fpr, tpr, _ = roc_curve(y_te_a, p)
        prob_true, prob_pred = calibration_curve(y_te_a, p, n_bins=5, strategy="quantile")

        def auc_stat(idx, p=p):
            if y_te_a[idx].min() == y_te_a[idx].max():
                return None
            return roc_auc_score(y_te_a[idx], p[idx])

        models[kind] = {
            "name": MODEL_NAMES[kind],
            "served": kind in SERVED,
            "best_params": {k.replace("model__", ""): v for k, v in search_by_kind[kind].best_params_.items()},
            "cv_auc": _r(search_by_kind[kind].best_score_),
            "test_auc": _r(roc_auc_score(y_te_a, p)),
            "test_auc_ci95": _bootstrap(rng, n_te, auc_stat),
            "brier": _r(brier_score_loss(y_te_a, p)),
            "cv_cost": float(policy.total_cost(y_tr_a, oof[kind], t)),
            "threshold": _r(t, 2),
            "at_policy_threshold": _outcome_block(y_te_a, p, t),
            "at_0_5": _outcome_block(y_te_a, p, 0.5),
            "roc": {"fpr": fpr.round(4).tolist(), "tpr": tpr.round(4).tolist()},
            "calibration": {"prob_true": prob_true.round(4).tolist(), "prob_pred": prob_pred.round(4).tolist()},
        }
        if kind in importance:
            ranked = sorted(importance[kind].items(), key=lambda item: item[1], reverse=True)
            models[kind]["importance"] = {k: _r(v, 5) for k, v in ranked}

    # ---- how sure are we? paired bootstrap on the 200 test rows ---------------------
    def cost_at(kind, t, idx):
        return policy.total_cost(y_te_a[idx], test_p[kind][idx], t)

    comparison = {
        "champion": champion,
        "challenger": challenger,
        "champion_rule": (
            "logistic regression unless the random forest is clearly cheaper "
            "(95% bootstrap interval of the cross-validated cost difference entirely below zero)"
        ),
        "cv_cost": {k: float(v) for k, v in cv_cost.items()},
        "cv_cost_rf_minus_lr": rf_vs_lr,
        "cv_cost_xgb_minus_champion": xgb_vs_champion,
        "cost_saving_vs_0_5": {
            "observed": float(
                policy.total_cost(y_te_a, test_p[champion], 0.5)
                - policy.total_cost(y_te_a, test_p[champion], thresholds[champion])
            ),
            "ci95": _bootstrap(
                rng, n_te, lambda i: cost_at(champion, 0.5, i) - cost_at(champion, thresholds[champion], i)
            ),
        },
        "cost_champion_minus_challenger": {
            "observed": float(
                policy.total_cost(y_te_a, test_p[champion], thresholds[champion])
                - policy.total_cost(y_te_a, test_p[challenger], thresholds[challenger])
            ),
            "ci95": _bootstrap(
                rng,
                n_te,
                lambda i: cost_at(champion, thresholds[champion], i) - cost_at(challenger, thresholds[challenger], i),
            ),
        },
        "test_rows": n_te,
        "test_defaults": int(y_te_a.sum()),
    }

    # ---- price of leaving sensitive attributes out ----------------------------------
    ablation = {}
    for kind in SERVED:
        search = _tune(kind, X_tr, y_tr, cv, exclude=())
        o = _oof(search.best_estimator_, X_tr, y_tr, cv)
        t = policy.optimal_threshold(y_tr_a, o)
        ablation[kind] = {
            "with_sensitive": {
                "cv_auc": _r(search.best_score_),
                "cv_cost": float(policy.total_cost(y_tr_a, o, t)),
                "threshold": _r(t, 2),
            },
            "without_sensitive": {
                "cv_auc": models[kind]["cv_auc"],
                "cv_cost": models[kind]["cv_cost"],
                "threshold": models[kind]["threshold"],
            },
        }

    # ---- group fairness audit on cross-validated predictions over all rows ----------
    p_all = _oof(fitted[champion], X, y, cv)
    y_all = y.to_numpy()
    age = X["age"].to_numpy()
    groups = {
        "sex (from personal_status)": np.where(X["personal_status"] == "A92", "female", "male").tolist(),
        "age": np.where(age < 25, "under 25", np.where(age < 40, "25 to 39", "40 and over")).tolist(),
        "foreign worker": np.where(X["foreign_worker"] == "A201", "yes", "no").tolist(),
    }
    fairness = {
        "model": champion,
        "threshold": _r(thresholds[champion], 2),
        "method": "5-fold cross-validated predictions for all 1,000 applicants, scored at the policy threshold",
        "excluded_from_model": SENSITIVE_FEATURES,
        "groups": _fairness(y_all, groups, p_all, thresholds[champion]),
        "price_of_excluding_sensitive_features": ablation,
    }

    # ---- decision policy ------------------------------------------------------------
    policy_doc = {
        "cost_matrix": {
            "approved_but_defaults": policy.DEFAULT_COST_FN,
            "rejected_but_would_repay": policy.DEFAULT_COST_FP,
            "source": "UCI Statlog (German Credit Data) documentation",
        },
        "thresholds": {k: _r(thresholds[k], 2) for k in SERVED},
        "champion": champion,
        "challenger": challenger,
        "selection": "minimum expected cost on 5-fold out-of-fold predictions for the 800 training rows",
        "review_rule": "if the champion and challenger disagree, flag the application for manual review",
    }

    metrics = {
        "dataset": {
            "name": "UCI Statlog German Credit Data",
            "rows": int(len(y)),
            "default_rate": _r(y.mean()),
            "sha256": digest,
            "train_rows": int(len(y_tr)),
            "test_rows": n_te,
            "currency": "Deutsche Mark (1994 data)",
        },
        "environment": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
            "shap": shap.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "policy": policy_doc,
        "models": models,
        "comparison": comparison,
    }

    # ---- write results (committed) --------------------------------------------------
    for name, payload in {"metrics.json": metrics, "fairness.json": fairness, "policy.json": policy_doc}.items():
        with open(os.path.join(results_path, name), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(_clean(payload), handle, indent=2, sort_keys=False)
            handle.write("\n")

    # ---- write the model bundle (not committed) -------------------------------------
    bundle = {
        "pipelines": {k: fitted[k] for k in SERVED},
        "background": background,
        "policy": policy_doc,
        "metrics": _clean(metrics),
        "fairness": _clean(fairness),
        "evaluation": {
            "y_train": y_tr_a,
            "oof": {k: oof[k] for k in SERVED},
            "y_test": y_te_a,
            "test": {k: test_p[k] for k in SERVED},
        },
        "meta": {
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "scikit_learn": sklearn.__version__,
            "data_sha256": digest,
        },
    }
    joblib.dump(bundle, os.path.join(artifacts_path, BUNDLE_NAME), compress=3)

    say("\nmodel   cv_auc  test_auc  threshold  cv_cost  test_cost@t  test_cost@0.5")
    for k in ["lr", "rf", "xgb"]:
        m = models[k]
        say(
            f"{k:6s} {m['cv_auc']:7.4f} {m['test_auc']:9.4f} {m['threshold']:9.2f} {m['cv_cost']:8.0f} "
            f"{m['at_policy_threshold']['cost']:12.0f} {m['at_0_5']['cost']:14.0f}"
        )
    say(f"champion: {champion} ({comparison['champion_rule']}); challenger: {challenger}")
    say(f"bundle -> {os.path.join(artifacts_path, BUNDLE_NAME)}")
    say(f"results -> {results_path}")
    return metrics
