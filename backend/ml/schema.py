"""Single source of truth for the application features.

The training script, the API validators and the tests all read from here, so
the accepted codes can never drift away from what the models were trained on.
Codes and meanings follow the UCI Statlog (German Credit Data) documentation.
"""

NUMERIC_FEATURES = [
    "duration",
    "credit_amount",
    "installment_rate",
    "residence_since",
    "age",
    "existing_credits",
    "num_dependents",
]

# Categorical features and their allowed codes (all present in the dataset).
CATEGORY_CODES = {
    "checking_status": ["A11", "A12", "A13", "A14"],
    "credit_history": ["A30", "A31", "A32", "A33", "A34"],
    "purpose": ["A40", "A41", "A42", "A43", "A44", "A45", "A46", "A48", "A49", "A410"],
    "savings_status": ["A61", "A62", "A63", "A64", "A65"],
    "employment": ["A71", "A72", "A73", "A74", "A75"],
    "personal_status": ["A91", "A92", "A93", "A94"],
    "other_parties": ["A101", "A102", "A103"],
    "property_magnitude": ["A121", "A122", "A123", "A124"],
    "other_payment_plans": ["A141", "A142", "A143"],
    "housing": ["A151", "A152", "A153"],
    "job": ["A171", "A172", "A173", "A174"],
    "own_telephone": ["A191", "A192"],
    "foreign_worker": ["A201", "A202"],
}
CATEGORICAL_FEATURES = list(CATEGORY_CODES)

# Column order of the raw training/inference frame.
FEATURES = [
    "checking_status",
    "duration",
    "credit_history",
    "purpose",
    "credit_amount",
    "savings_status",
    "employment",
    "installment_rate",
    "personal_status",
    "other_parties",
    "residence_since",
    "property_magnitude",
    "age",
    "other_payment_plans",
    "housing",
    "existing_credits",
    "job",
    "num_dependents",
    "own_telephone",
    "foreign_worker",
]

# Accepted range per numeric feature (inclusive). Wider than the training data
# on purpose so the API rejects nonsense, not unusual-but-possible applicants.
NUMERIC_RANGES = {
    "duration": (1, 120),
    "credit_amount": (1, 100000),
    "installment_rate": (1, 4),
    "residence_since": (1, 10),
    "age": (18, 100),
    "existing_credits": (1, 10),
    "num_dependents": (1, 10),
}

FEATURE_DEFAULTS = {
    "checking_status": "A14",
    "duration": 12,
    "credit_history": "A32",
    "purpose": "A40",
    "credit_amount": 3000,
    "savings_status": "A61",
    "employment": "A73",
    "installment_rate": 2,
    "personal_status": "A93",
    "other_parties": "A101",
    "residence_since": 2,
    "property_magnitude": "A123",
    "age": 35,
    "other_payment_plans": "A143",
    "housing": "A152",
    "existing_credits": 1,
    "job": "A173",
    "num_dependents": 1,
    "own_telephone": "A191",
    "foreign_worker": "A201",
}

FEATURE_LABELS = {
    "checking_status": "Checking account status",
    "duration": "Loan duration (months)",
    "credit_history": "Credit history",
    "purpose": "Loan purpose",
    "credit_amount": "Credit amount",
    "savings_status": "Savings balance",
    "employment": "Employment duration",
    "installment_rate": "Installment rate (coded 1 to 4)",
    "personal_status": "Personal status and sex",
    "other_parties": "Co-applicant or guarantor",
    "residence_since": "Years at residence",
    "property_magnitude": "Property owned",
    "age": "Age",
    "other_payment_plans": "Other installment plans",
    "housing": "Housing",
    "existing_credits": "Existing credits at this bank",
    "job": "Job type",
    "num_dependents": "Number of dependents",
    "own_telephone": "Has telephone",
    "foreign_worker": "Foreign worker",
}

# Features that describe who the applicant is rather than how they behave.
# personal_status encodes sex and marital status. The scoring models never see
# these three: training measures the price of dropping them (see
# results/fairness.json) and the answer is "no measurable loss". They are still
# accepted and stored, only so outcomes can be audited by group.
SENSITIVE_FEATURES = ["personal_status", "age", "foreign_worker"]
SCORING_FEATURES = [f for f in FEATURES if f not in SENSITIVE_FEATURES]
