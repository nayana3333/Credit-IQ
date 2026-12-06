import io

from .samples import HIGH_RISK, LOW_RISK, SAMPLE, without_sensitive


def simulate(client, **extra):
    return client.post("/api/v1/ml/simulate", json={**SAMPLE, **extra})


def test_simulation_returns_one_row_per_value_and_risk_rises_with_amount(client):
    res = simulate(client, vary_field="credit_amount", vary_range=[500, 3000, 9000, 16000])
    assert res.status_code == 200
    rows = res.get_json()
    assert [r["value"] for r in rows] == [500, 3000, 9000, 16000]
    risks = [r["lr_bad_probability"] for r in rows]
    assert risks == sorted(risks)


def test_simulation_default_range_works(client):
    assert len(simulate(client).get_json()) == 7


def test_simulation_rejects_fields_the_model_does_not_use(client):
    assert simulate(client, vary_field="age", vary_range=[20, 30]).status_code == 400
    assert simulate(client, vary_field="not_a_field", vary_range=[1]).status_code == 400


def test_simulation_caps_the_number_of_points(client):
    assert simulate(client, vary_range=list(range(1000, 1000 + 21))).status_code == 400
    assert simulate(client, vary_range=[]).status_code == 200  # empty falls back to the default range


def test_simulation_validates_every_value(client):
    res = simulate(client, vary_field="duration", vary_range=[12, 9999])
    assert res.status_code == 400
    assert "duration" in res.get_json()["field_errors"]


def test_batch_scores_valid_rows_and_reports_invalid_ones(client):
    rows = [SAMPLE, LOW_RISK, {**SAMPLE, "duration": -5}, HIGH_RISK]
    res = client.post("/api/v1/ml/batch", json={"rows": rows})
    assert res.status_code == 200
    data = res.get_json()
    assert data["summary"]["total"] == 4
    assert data["summary"]["invalid"] == 1
    assert data["summary"]["approved"] + data["summary"]["rejected"] == 3
    assert "field_errors" in data["results"][2]
    assert data["results"][1]["final_decision"] == "approved"
    assert data["results"][3]["top_factor"]


def test_batch_accepts_a_csv_upload_with_text_values(client):
    header = list(without_sensitive(SAMPLE))
    line = ",".join(str(SAMPLE[k]) for k in header)
    csv_bytes = ("﻿" + ",".join(header) + "\n" + line + "\n").encode("utf-8")
    res = client.post(
        "/api/v1/ml/batch", data={"file": (io.BytesIO(csv_bytes), "apps.csv")}, content_type="multipart/form-data"
    )
    assert res.status_code == 200
    assert res.get_json()["summary"]["total"] == 1
    assert res.get_json()["summary"]["invalid"] == 0


def test_batch_limits(client):
    assert client.post("/api/v1/ml/batch", json={"rows": [SAMPLE] * 101}).status_code == 400
    assert client.post("/api/v1/ml/batch", json={"rows": []}).status_code == 400
    assert (
        client.post(
            "/api/v1/ml/batch",
            data={"file": (io.BytesIO(b"\xff\xfe\x00bad"), "x.csv")},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
