"""SHAP explanations, aggregated back to the original application fields."""

import numpy as np
import shap

from .schema import CATEGORICAL_FEATURES, FEATURE_LABELS


def group_of(transformed_name):
    """'cat__purpose_A40' -> 'purpose', 'amt__credit_amount' -> 'credit_amount'."""
    rest = transformed_name.split("__", 1)[1]
    for feature in sorted(CATEGORICAL_FEATURES, key=len, reverse=True):
        if rest.startswith(feature + "_"):
            return feature
    return rest


class Explainer:
    """Wraps SHAP for one fitted pipeline.

    Contributions are for the 'default' class and are summed across the
    one-hot columns of each field, so the output is one number per application
    field. They are additive: base value + sum of contributions = model output.
    Units differ by model (log-odds for the linear model, probability for the
    forest), so compare factors within one model, not across models.
    """

    def __init__(self, pipeline, kind, background):
        self.prep = pipeline.named_steps["prep"]
        model = pipeline.named_steps["model"]
        names = list(self.prep.get_feature_names_out())
        self.features = []
        self.index = {}
        for i, name in enumerate(names):
            feature = group_of(name)
            if feature not in self.index:
                self.features.append(feature)
                self.index[feature] = []
            self.index[feature].append(i)
        if kind == "lr":
            self.explainer = shap.LinearExplainer(model, self.prep.transform(background))
        else:
            self.explainer = shap.TreeExplainer(model)

    def contributions(self, frame):
        """Return {field: contribution to default risk} for the first row of `frame`."""
        values = self.explainer.shap_values(self.prep.transform(frame))
        if isinstance(values, list):
            values = values[1]
        values = np.asarray(values)
        row = values[0, :, 1] if values.ndim == 3 else values[0]
        return {f: float(row[idx].sum()) for f, idx in self.index.items()}

    @property
    def base_value(self):
        """Model output for an 'average' applicant; contributions add up from here."""
        value = np.asarray(self.explainer.expected_value)
        return float(value[1]) if value.ndim else float(value)

    def mean_abs(self, frame):
        values = self.explainer.shap_values(self.prep.transform(frame))
        if isinstance(values, list):
            values = values[1]
        values = np.asarray(values)
        if values.ndim == 3:
            values = values[:, :, 1]
        return {f: float(np.abs(values[:, idx].sum(axis=1)).mean()) for f, idx in self.index.items()}


def top_reasons(contributions, limit=5):
    ranked = sorted(contributions.items(), key=lambda item: abs(item[1]), reverse=True)[:limit]
    return [
        {
            "feature": feature,
            "label": FEATURE_LABELS.get(feature, feature),
            "impact": round(value, 4),
            # 'negative' = pushes toward rejection (raises default risk)
            "direction": "negative" if value > 0 else "positive",
        }
        for feature, value in ranked
    ]
