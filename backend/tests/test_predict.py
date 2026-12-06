import pytest

from ml.schema import FEATURES, SCORING_FEATURES, SENSITIVE_FEATURES

from .samples import HIGH_RISK, LOW_RISK, SAMPLE, without_sensitive


def predict(client, payload, **kwargs):
    return client.post("/api/v1/ml/predict", json=payload, **kwargs)


def test_prediction_structure(client):
    res = predict(client, SAMPLE)
    assert res.status_code == 200
    data = res.get_json()
    assert data["champion"] in ("lr", "rf")
    assert data["final_decision"] == data[data["champion"]]["decision"]
    assert data["needs_review"] is (not data["consensus"])
    for key in ("lr", "rf"):
        model = data[key]
        assert model["decision"] in ("approved", "rejected")
        assert model["bad_probability"] + model["good_probability"] == pytest.approx(1, abs=1e-3)
        assert 0 < model["threshold"] < 1
        assert model["risk_level"] in ("low", "moderate", "high")
        assert 1 <= len(model["shap_reasons"]) <= 5


def test_decision_is_the_probability_compared_with_the_policy_threshold(client):
    data = predict(client, SAMPLE).get_json()
    for key in ("lr", "rf"):
        model = data[key]
        rejected = model["bad_probability"] >= model["threshold"]
        assert model["decision"] == ("rejected" if rejected else "approved")


def test_clear_cases_get_the_expected_decision(client):
    assert predict(client, LOW_RISK).get_json()["final_decision"] == "approved"
    assert predict(client, HIGH_RISK).get_json()["final_decision"] == "rejected"


def test_sensitive_attributes_do_not_change_the_score(client):
    """Age, personal status (sex) and foreign-worker status are stored for auditing, never scored."""
    base = predict(client, SAMPLE).get_json()
    changed = predict(client, {**SAMPLE, "age": 19, "personal_status": "A92", "foreign_worker": "A202"}).get_json()
    for key in ("lr", "rf"):
        assert base[key]["bad_probability"] == changed[key]["bad_probability"]
    assert predict(client, without_sensitive(SAMPLE)).status_code == 200


def test_explanations_never_cite_a_sensitive_attribute(client):
    data = predict(client, HIGH_RISK).get_json()
    cited = {r["feature"] for key in ("lr", "rf") for r in data[key]["shap_reasons"]}
    assert cited
    assert not cited & set(SENSITIVE_FEATURES)


def test_larger_longer_loans_are_riskier(client):
    """Domain sanity on the model output itself (not on local explanations)."""
    small = predict(client, {**SAMPLE, "credit_amount": 500, "duration": 6}).get_json()
    large = predict(client, {**SAMPLE, "credit_amount": 17000, "duration": 60}).get_json()
    for key in ("lr", "rf"):
        assert large[key]["bad_probability"] > small[key]["bad_probability"]


def test_a_missing_scoring_field_is_rejected_not_filled_in(client):
    for field in SCORING_FEATURES:
        payload = {k: v for k, v in SAMPLE.items() if k != field}
        res = predict(client, payload)
        assert res.status_code == 400, field
        assert field in res.get_json()["field_errors"]


@pytest.mark.parametrize(
    "override, field",
    [
        ({"checking_status": "NOT_A_CODE"}, "checking_status"),
        ({"purpose": "A47"}, "purpose"),  # a valid UCI code that never occurs in the data
        ({"age": 500}, "age"),
        ({"duration": -5}, "duration"),
        ({"credit_amount": 0}, "credit_amount"),
        ({"installment_rate": 9}, "installment_rate"),
    ],
)
def test_invalid_values_are_rejected_with_the_field_name(client, override, field):
    res = predict(client, {**SAMPLE, **override})
    assert res.status_code == 400
    assert field in res.get_json()["field_errors"]


@pytest.mark.parametrize("body", [None, [], "text", 5])
def test_non_object_bodies_do_not_crash(client, body):
    res = client.post("/api/v1/ml/predict", json=body)
    assert res.status_code == 400


def test_signed_in_prediction_is_saved_and_readable_only_by_its_owner(client, auth_headers, other_headers):
    saved = predict(client, SAMPLE, headers=auth_headers).get_json()
    application_id = saved["application_id"]
    assert application_id

    mine = client.get(f"/api/v1/ml/applications/{application_id}", headers=auth_headers)
    assert mine.status_code == 200
    body = mine.get_json()
    # A stored application reads back in the same shape /predict returned it.
    assert body["final_decision"] == saved["final_decision"]
    assert body["champion"] == saved["champion"]
    assert body["lr"]["shap_reasons"] and body["rf"]["shap_reasons"]
    for key in ("lr", "rf"):
        assert body[key]["bad_probability"] == saved[key]["bad_probability"]
        assert body[key]["threshold"] == saved[key]["threshold"]
        assert body[key]["risk_level"] == saved[key]["risk_level"]
    assert body["input_summary"]["credit_amount"] == SAMPLE["credit_amount"]
    assert body["policy"] == saved["policy"]

    assert client.get(f"/api/v1/ml/applications/{application_id}", headers=other_headers).status_code == 404
    assert client.get("/api/v1/ml/applications", headers=other_headers).get_json() == []


def test_anonymous_prediction_is_not_saved(client):
    assert predict(client, SAMPLE).get_json()["application_id"] is None


def test_save_false_scores_without_storing(client, auth_headers):
    before = len(client.get("/api/v1/ml/applications", headers=auth_headers).get_json())
    res = client.post("/api/v1/ml/predict?save=false", json=SAMPLE, headers=auth_headers)
    assert res.status_code == 200
    assert res.get_json()["application_id"] is None
    after = len(client.get("/api/v1/ml/applications", headers=auth_headers).get_json())
    assert after == before


def test_all_features_are_covered_by_the_schema():
    assert set(SCORING_FEATURES) | set(SENSITIVE_FEATURES) == set(FEATURES)
