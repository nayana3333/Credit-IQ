"""Preprocessing and model definitions.

Every model is a scikit-learn Pipeline that takes the *raw* application
columns. Preprocessing is fitted inside cross-validation folds, and the same
fitted object is what the API calls, so there is no separate scaler or
encoder file that could fall out of sync with the model.
"""

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from .schema import CATEGORICAL_FEATURES, CATEGORY_CODES, NUMERIC_FEATURES

RANDOM_STATE = 42


def build_preprocessor(exclude=()):
    """One-hot for categorical codes, log + scale for the skewed amount, scale for other numbers.

    Categorical codes are one-hot encoded rather than mapped to integers: the
    codes (A11, A12, ...) have no reliable numeric order, and an integer
    mapping would hand a linear model an order that does not exist.
    """
    cat = [f for f in CATEGORICAL_FEATURES if f not in exclude]
    num = [f for f in NUMERIC_FEATURES if f not in exclude and f != "credit_amount"]
    transformers = [
        (
            "cat",
            OneHotEncoder(
                categories=[CATEGORY_CODES[f] for f in cat],
                handle_unknown="error",
                sparse_output=False,
            ),
            cat,
        ),
        ("num", StandardScaler(), num),
    ]
    if "credit_amount" not in exclude:
        transformers.append(
            (
                "amt",
                Pipeline(
                    [
                        ("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
                        ("scale", StandardScaler()),
                    ]
                ),
                ["credit_amount"],
            )
        )
    return ColumnTransformer(transformers, remainder="drop", verbose_feature_names_out=True)


def make_pipeline(kind, exclude=()):
    if kind == "lr":
        model = LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)
    elif kind == "rf":
        model = RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=1)
    elif kind == "xgb":
        model = XGBClassifier(random_state=RANDOM_STATE, eval_metric="logloss", n_jobs=1)
    else:
        raise ValueError(f"unknown model kind: {kind}")
    return Pipeline([("prep", build_preprocessor(exclude)), ("model", model)])


# Small grids on purpose: 800 training rows do not justify a large search, and
# a small grid keeps CI and the Docker build fast and deterministic.
PARAM_GRIDS = {
    "lr": {"model__C": [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0]},
    "rf": {
        "model__n_estimators": [200, 400],
        "model__max_depth": [None, 6, 10],
        "model__min_samples_leaf": [1, 3, 5],
    },
    "xgb": {
        "model__n_estimators": [100, 200],
        "model__max_depth": [2, 3, 4],
        "model__learning_rate": [0.03, 0.1],
    },
}

MODEL_NAMES = {"lr": "Logistic Regression", "rf": "Random Forest", "xgb": "XGBoost"}
