"""End-to-end check of a running CreditIQ instance: health, the web app, demo sign-in, scoring.

    python scripts/smoke_test.py http://localhost:8080

Uses only the standard library so it runs anywhere (CI, a laptop, a deploy hook).
Exit code 0 means every check passed.
"""

import json
import sys
import time
import urllib.error
import urllib.request

APPLICATION = {
    "checking_status": "A11",
    "duration": 36,
    "credit_history": "A34",
    "purpose": "A49",
    "credit_amount": 9000,
    "savings_status": "A61",
    "employment": "A72",
    "installment_rate": 4,
    "other_parties": "A101",
    "residence_since": 2,
    "property_magnitude": "A124",
    "other_payment_plans": "A143",
    "housing": "A151",
    "existing_credits": 2,
    "job": "A172",
    "num_dependents": 1,
    "own_telephone": "A191",
}


def call(base, path, body=None, token=None, timeout=30):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, headers=headers, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            return response.status, raw
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def wait_until_healthy(base, seconds):
    deadline = time.time() + seconds
    status = None
    while time.time() < deadline:
        try:
            status, raw = call(base, "/api/v1/health", timeout=5)
            if status == 200:
                return json.loads(raw)
        except OSError:
            pass
        time.sleep(2)
    raise SystemExit(f"FAIL: the app did not become healthy within {seconds}s (last status {status})")


def check(condition, message):
    print(("ok   " if condition else "FAIL ") + message)
    if not condition:
        raise SystemExit(1)


def main(base, wait=120):
    base = base.rstrip("/")
    health = wait_until_healthy(base, wait)
    check(health["status"] == "ok" and health["database"] and health["models"]["loaded"], f"health: {health}")

    status, raw = call(base, "/")
    check(status == 200 and b'id="root"' in raw, "the web app is served at /")

    status, _ = call(base, "/api/v1/nope")
    check(status == 404, "unknown API paths return 404, not the web app")

    status, raw = call(base, "/api/v1/auth/demo", body={})
    check(status == 200, "demo sign-in works")
    token = json.loads(raw)["access_token"]

    status, raw = call(base, "/api/v1/ml/applications", token=token)
    applications = json.loads(raw)
    check(status == 200 and len(applications) == 6, "the demo sandbox holds six sample applications")

    status, raw = call(base, "/api/v1/ml/predict?save=false", body=APPLICATION, token=token)
    result = json.loads(raw)
    check(status == 200 and result["final_decision"] in ("approved", "rejected"), f"a new application is scored: {result['final_decision']}")
    check(len(result[result["champion"]]["shap_reasons"]) >= 1, "the decision comes with reasons")

    status, raw = call(base, "/api/v1/ml/applications", token=token)
    check(len(json.loads(raw)) == 6, "save=false did not store the experiment")

    status, _ = call(base, "/api/v1/ml/applications")
    check(status == 401, "applications need a sign-in")

    status, raw = call(base, "/api/v1/ml/metrics")
    check(status == 200 and json.loads(raw)["policy"]["champion"] == result["champion"], "served metrics match the deciding model")
    print("All checks passed.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5000")
