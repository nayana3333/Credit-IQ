from ml.schema import FEATURES, SENSITIVE_FEATURES
from tests.samples import SAMPLE


def test_register_then_login(client):
    res = client.post(
        "/api/v1/auth/register", json={"name": "Asha", "email": "Asha@Example.com", "password": "secret123"}
    )
    assert res.status_code == 201
    res = client.post("/api/v1/auth/login", json={"email": "asha@example.com", "password": "secret123"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["user"]["email"] == "asha@example.com"
    assert body["access_token"]


def test_login_with_unknown_email_does_not_create_an_account(client):
    res = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "whatever123"})
    assert res.status_code == 401
    again = client.post(
        "/api/v1/auth/register", json={"name": "Nobody", "email": "nobody@example.com", "password": "whatever123"}
    )
    assert again.status_code == 201  # still free to register, so login did not create it


def test_wrong_password_and_unknown_user_give_the_same_message(client):
    client.post("/api/v1/auth/register", json={"name": "A", "email": "a@example.com", "password": "secret123"})
    wrong = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "nope-nope-1"})
    unknown = client.post("/api/v1/auth/login", json={"email": "b@example.com", "password": "nope-nope-1"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json()


def test_register_validation(client):
    base = {"name": "A", "email": "a@example.com", "password": "secret123"}
    assert client.post("/api/v1/auth/register", json={**base, "email": "not-an-email"}).status_code == 400
    assert client.post("/api/v1/auth/register", json={**base, "password": "short1"}).status_code == 400
    assert client.post("/api/v1/auth/register", json={**base, "password": "nodigitshere"}).status_code == 400
    assert client.post("/api/v1/auth/register", json={"email": "a@example.com"}).status_code == 400


def test_duplicate_email_is_rejected(client):
    body = {"name": "A", "email": "a@example.com", "password": "secret123"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    assert client.post("/api/v1/auth/register", json=body).status_code == 409


def test_profile_requires_a_token(client, auth_headers):
    assert client.get("/api/v1/auth/profile").status_code == 401
    res = client.get("/api/v1/auth/profile", headers=auth_headers)
    assert res.status_code == 200
    assert res.get_json()["email"] == "testuser@example.com"


def test_demo_login_seeds_applications_scored_by_the_real_models(client, bundle):
    res = client.post("/api/v1/auth/demo")
    assert res.status_code == 200
    headers = {"Authorization": f"Bearer {res.get_json()['access_token']}"}
    applications = client.get("/api/v1/ml/applications", headers=headers).get_json()
    assert len(applications) == 6
    decisions = {a["final_decision"] for a in applications}
    assert decisions == {"approved", "rejected"}  # the demo shows both outcomes
    assert any(a["needs_review"] for a in applications)  # and a case where the models disagree

    # Stored values must equal what the model says now, not hand-written numbers.
    detail = client.get(f"/api/v1/ml/applications/{applications[0]['id']}", headers=headers).get_json()
    scoring_fields = [f for f in FEATURES if f not in SENSITIVE_FEATURES]
    record = {name: detail["input_summary"][name] for name in scoring_fields}
    fresh = bundle.score(record)
    assert abs(detail["lr"]["bad_probability"] - fresh["lr"]["bad_probability"]) < 1e-4
    assert abs(detail["rf"]["bad_probability"] - fresh["rf"]["bad_probability"]) < 1e-4
    assert detail["final_decision"] == fresh["final_decision"]


def _demo(client):
    body = client.post("/api/v1/auth/demo").get_json()
    return body, {"Authorization": f"Bearer {body['access_token']}"}


def test_every_demo_sign_in_gets_a_private_sandbox(client):
    first, first_headers = _demo(client)
    second, second_headers = _demo(client)
    assert first["user"]["email"] != second["user"]["email"]
    assert first["user"]["email"].endswith("@creditiq.demo")

    # Something one visitor does is invisible to the next.
    sample = SAMPLE
    assert client.post("/api/v1/ml/predict", json=sample, headers=first_headers).get_json()["application_id"]
    assert len(client.get("/api/v1/ml/applications", headers=first_headers).get_json()) == 7
    assert len(client.get("/api/v1/ml/applications", headers=second_headers).get_json()) == 6


def test_no_public_demo_password_exists(client):
    body, _ = _demo(client)
    for guess in ("demo12345", "password", "demo"):
        res = client.post("/api/v1/auth/login", json={"email": body["user"]["email"], "password": guess})
        assert res.status_code == 401
    res = client.post("/api/v1/auth/login", json={"email": "demo@creditiq.com", "password": "demo12345"})
    assert res.status_code == 401


def test_old_sandboxes_are_removed(client, app):
    from datetime import timedelta

    from app.extensions import db
    from app.models import CreditApplication, User, utcnow

    old, _ = _demo(client)
    user = User.query.filter_by(email=old["user"]["email"]).one()
    user.created_at = utcnow() - timedelta(hours=25)
    db.session.commit()
    old_email = user.email

    new, _ = _demo(client)  # the next sign-in prunes expired sandboxes
    assert User.query.filter_by(email=old_email).first() is None
    # Only the new sandbox's six applications remain (ids can be reused, so count rather than look up by id).
    assert CreditApplication.query.count() == 6
    assert User.query.filter_by(email=new["user"]["email"]).count() == 1


def test_dashboard_summarises_only_the_signed_in_users_applications(client):
    token = client.post("/api/v1/auth/demo").get_json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    data = client.get("/api/v1/dashboard", headers=headers).get_json()
    assert data["total_applications"] == data["approved"] + data["rejected"]
    assert data["approved"] >= 1 and data["rejected"] >= 1
    assert 0 <= data["approval_rate"] <= 1
    assert data["champion"] in ("lr", "rf")
    assert 0.7 < data["model_test_auc"] < 1
    assert data["latest_application"]["id"] == data["recent_applications"][0]["id"]

    # A brand-new user starts empty and does not see the demo account's data.
    client.post("/api/v1/auth/register", json={"name": "New", "email": "new@example.com", "password": "secret123"})
    login = client.post("/api/v1/auth/login", json={"email": "new@example.com", "password": "secret123"})
    empty = client.get(
        "/api/v1/dashboard", headers={"Authorization": f"Bearer {login.get_json()['access_token']}"}
    ).get_json()
    assert empty["total_applications"] == 0
    assert empty["latest_application"] is None


def test_dashboard_requires_sign_in(client):
    assert client.get("/api/v1/dashboard").status_code == 401
