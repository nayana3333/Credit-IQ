from ml import policy


def get(client, **params):
    return client.get("/api/v1/ml/business-impact", query_string=params)


def test_default_costs_match_the_uci_cost_matrix(client):
    data = get(client).get_json()
    assert data["assumptions"]["cost_missed_default"] == 5
    assert data["assumptions"]["cost_wrong_rejection"] == 1
    assert data["test_rows"] == 200
    assert set(data["models"]) == {"lr", "rf"}


def test_numbers_are_computed_from_held_out_predictions_not_typed_in(client, bundle):
    data = get(client).get_json()
    ev = bundle.evaluation
    for key, model in data["models"].items():
        for row in model["curve"]:
            tp, fp, fn, tn = policy.outcome_counts(ev["y_test"], ev["test"][key], row["threshold"])
            assert row["missed_defaults"] == fn
            assert row["wrongly_rejected"] == fp
            assert row["cost"] == 5 * fn + fp
            assert row["approval_rate"] == round((fn + tn) / len(ev["y_test"]), 4)


def test_the_optimal_cutoff_moves_with_the_cost_ratio(client):
    cautious = get(client, cost_missed_default=10, cost_wrong_rejection=1).get_json()
    even = get(client, cost_missed_default=1, cost_wrong_rejection=1).get_json()
    for key in ("lr", "rf"):
        assert cautious["models"][key]["optimal_threshold"] < even["models"][key]["optimal_threshold"]


def test_optimal_cutoff_is_never_costlier_on_training_data_than_half(client, bundle):
    ev = bundle.evaluation
    for key, model in get(client).get_json()["models"].items():
        chosen = policy.total_cost(ev["y_train"], ev["oof"][key], model["optimal_threshold"])
        assert chosen <= policy.total_cost(ev["y_train"], ev["oof"][key], 0.5)


def test_bad_cost_inputs_are_rejected(client):
    assert get(client, cost_missed_default="abc").status_code == 400
    assert get(client, cost_missed_default=0).status_code == 400
    assert get(client, cost_wrong_rejection=5000).status_code == 400
