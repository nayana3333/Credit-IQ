"""Application payloads shared by the tests."""

# Every scoring field plus the three optional sensitive ones.
SAMPLE = {
    "checking_status": "A11",
    "duration": 24,
    "credit_history": "A34",
    "purpose": "A40",
    "credit_amount": 3000,
    "savings_status": "A65",
    "employment": "A73",
    "installment_rate": 2,
    "personal_status": "A93",
    "other_parties": "A101",
    "residence_since": 2,
    "property_magnitude": "A121",
    "age": 35,
    "other_payment_plans": "A143",
    "housing": "A152",
    "existing_credits": 1,
    "job": "A173",
    "num_dependents": 1,
    "own_telephone": "A192",
    "foreign_worker": "A201",
}

LOW_RISK = {
    **SAMPLE,
    "checking_status": "A14",
    "duration": 12,
    "credit_amount": 1500,
    "savings_status": "A64",
    "employment": "A75",
    "credit_history": "A32",
}
HIGH_RISK = {
    **SAMPLE,
    "checking_status": "A11",
    "duration": 48,
    "credit_amount": 12000,
    "savings_status": "A61",
    "employment": "A71",
    "credit_history": "A31",
}

SENSITIVE = ("personal_status", "age", "foreign_worker")


def without_sensitive(record):
    return {k: v for k, v in record.items() if k not in SENSITIVE}
