// Field names, codes and wording follow the UCI Statlog (German Credit Data) documentation.
// A test in backend/tests/test_frontend_contract.py keeps these codes identical to the ones the models were trained on.

export const FEATURE_LABELS = {
  checking_status: "Checking account status",
  duration: "Loan duration (months)",
  credit_history: "Credit history",
  purpose: "Loan purpose",
  credit_amount: "Credit amount",
  savings_status: "Savings balance",
  employment: "Employment duration",
  installment_rate: "Installment rate (coded 1 to 4)",
  personal_status: "Personal status and sex",
  other_parties: "Co-applicant or guarantor",
  residence_since: "Years at residence",
  property_magnitude: "Property owned",
  age: "Age",
  other_payment_plans: "Other installment plans",
  housing: "Housing",
  existing_credits: "Existing credits at this bank",
  job: "Job type",
  num_dependents: "Number of dependents",
  own_telephone: "Has telephone",
  foreign_worker: "Foreign worker",
};

// Never used to score. Accepted and stored only so outcomes can be audited by group.
export const SENSITIVE_FIELDS = ["personal_status", "age", "foreign_worker"];

export const VALUE_LABELS = {
  checking_status: { A11: "Below 0 DM", A12: "0 to 200 DM", A13: "200 DM or more", A14: "No checking account" },
  credit_history: {
    A30: "No credits taken / all paid back",
    A31: "All credits at this bank paid back",
    A32: "Existing credits paid back so far",
    A33: "Delay in paying back in the past",
    A34: "Critical account / credits elsewhere",
  },
  purpose: {
    A40: "New car",
    A41: "Used car",
    A42: "Furniture / equipment",
    A43: "Radio / television",
    A44: "Domestic appliances",
    A45: "Repairs",
    A46: "Education",
    A48: "Retraining",
    A49: "Business",
    A410: "Other",
  },
  savings_status: { A61: "Below 100 DM", A62: "100 to 500 DM", A63: "500 to 1000 DM", A64: "1000 DM or more", A65: "Unknown / no savings" },
  employment: { A71: "Unemployed", A72: "Under 1 year", A73: "1 to 4 years", A74: "4 to 7 years", A75: "7 years or more" },
  personal_status: {
    A91: "Male, divorced or separated",
    A92: "Female, divorced, separated or married",
    A93: "Male, single",
    A94: "Male, married or widowed",
  },
  other_parties: { A101: "None", A102: "Co-applicant", A103: "Guarantor" },
  property_magnitude: { A121: "Real estate", A122: "Savings agreement / life insurance", A123: "Car or other", A124: "Unknown / no property" },
  other_payment_plans: { A141: "Bank", A142: "Stores", A143: "None" },
  housing: { A151: "Rent", A152: "Own", A153: "Free" },
  job: { A171: "Unemployed / unskilled non-resident", A172: "Unskilled resident", A173: "Skilled employee", A174: "Management / highly qualified" },
  own_telephone: { A191: "No", A192: "Yes" },
  foreign_worker: { A201: "Yes", A202: "No" },
};

// [min, max, step] for the sliders. These follow the range seen in training data;
// the API itself accepts a wider range and rejects only impossible values.
export const NUMERIC_RANGES = {
  duration: [4, 72, 1],
  credit_amount: [250, 18424, 50],
  installment_rate: [1, 4, 1],
  residence_since: [1, 4, 1],
  age: [19, 75, 1],
  existing_credits: [1, 4, 1],
  num_dependents: [1, 2, 1],
};

// The fields every application must have (the models' inputs).
export const SCORING_FIELDS = [
  "checking_status",
  "duration",
  "credit_history",
  "purpose",
  "credit_amount",
  "savings_status",
  "employment",
  "installment_rate",
  "other_parties",
  "residence_since",
  "property_magnitude",
  "other_payment_plans",
  "housing",
  "existing_credits",
  "job",
  "num_dependents",
  "own_telephone",
];

export const DEFAULT_APPLICATION = {
  checking_status: "A14",
  duration: 12,
  credit_history: "A32",
  purpose: "A40",
  credit_amount: 3000,
  savings_status: "A61",
  employment: "A73",
  installment_rate: 2,
  other_parties: "A101",
  residence_since: 2,
  property_magnitude: "A123",
  other_payment_plans: "A143",
  housing: "A152",
  existing_credits: 1,
  job: "A173",
  num_dependents: 1,
  own_telephone: "A191",
};

export const optionSets = Object.fromEntries(Object.entries(VALUE_LABELS).map(([key, labels]) => [key, Object.keys(labels)]));

export const CURRENCY_NOTE = "Amounts are in Deutsche Mark (DM). The training data is the 1994 UCI German Credit set.";

export const displayValue = (field, value) => VALUE_LABELS[field]?.[value] ?? value;
export const percent = (value, digits = 0) => `${((Number(value) || 0) * 100).toFixed(digits)}%`;
export const money = (value) => `${Math.round(Number(value) || 0).toLocaleString("en-US")} DM`;

export function formatValue(field, value) {
  if (value === null || value === undefined || value === "") return "Not provided";
  if (field === "credit_amount") return money(value);
  if (field === "duration") return `${value} months`;
  return displayValue(field, value);
}
