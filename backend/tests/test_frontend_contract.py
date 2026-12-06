"""The UI keeps its own copy of the field codes and labels. These tests fail if it drifts from the models' schema."""

import os
import re

import pytest

from ml.schema import (
    CATEGORY_CODES,
    FEATURE_DEFAULTS,
    FEATURE_LABELS,
    FEATURES,
    NUMERIC_RANGES,
    SCORING_FEATURES,
    SENSITIVE_FEATURES,
)

SOURCE = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "creditFeatures.js")


@pytest.fixture(scope="module")
def js():
    with open(SOURCE, encoding="utf-8") as handle:
        return handle.read()


def block(js, name, opener="{", closer="}"):
    """Text between the brackets of `export const <name> = ...;`."""
    start = js.index(f"export const {name} = ") + len(f"export const {name} = ")
    assert js[start] == opener, name
    depth = 0
    for index in range(start, len(js)):
        depth += js[index] == opener
        depth -= js[index] == closer
        if depth == 0:
            return js[start + 1 : index]
    raise AssertionError(f"unterminated {name}")


def quoted_list(text):
    return re.findall(r'"([^"]+)"', text)


def test_every_category_code_has_a_label_and_nothing_extra(js):
    labels = {}
    body = block(js, "VALUE_LABELS")
    for field, inner in re.findall(r"(\w+): \{(.*?)\}", body, flags=re.S):
        labels[field] = re.findall(r"\b(A\d+):", inner)
    assert set(labels) == set(CATEGORY_CODES)
    for field, codes in CATEGORY_CODES.items():
        assert sorted(labels[field]) == sorted(codes), field


def test_field_lists_match_the_backend(js):
    assert quoted_list(block(js, "SCORING_FIELDS", "[", "]")) == SCORING_FEATURES
    assert quoted_list(block(js, "SENSITIVE_FIELDS", "[", "]")) == SENSITIVE_FEATURES


def test_every_field_has_the_same_label_as_the_backend(js):
    pairs = dict(re.findall(r'(\w+): "([^"]*)"', block(js, "FEATURE_LABELS")))
    assert pairs == FEATURE_LABELS


def test_default_application_is_valid_and_matches_the_backend_defaults(js):
    body = block(js, "DEFAULT_APPLICATION")
    values = {}
    for key, raw in re.findall(r"(\w+): (\"[^\"]*\"|\d+)", body):
        values[key] = raw.strip('"') if raw.startswith('"') else int(raw)
    assert set(values) == set(SCORING_FEATURES)
    for field, value in values.items():
        assert value == FEATURE_DEFAULTS[field], field
        if field in CATEGORY_CODES:
            assert value in CATEGORY_CODES[field]
        else:
            low, high = NUMERIC_RANGES[field]
            assert low <= value <= high


def test_slider_ranges_stay_inside_what_the_api_accepts(js):
    body = block(js, "NUMERIC_RANGES")
    for field, low, high in re.findall(r"(\w+): \[(\d+), (\d+), \d+\]", body):
        api_low, api_high = NUMERIC_RANGES[field]
        assert api_low <= int(low) < int(high) <= api_high, field


def test_feature_names_cover_the_schema(js):
    assert set(FEATURE_LABELS) == set(FEATURES)
