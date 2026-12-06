import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { api, setAuthToken } from "../api";
import {
  CURRENCY_NOTE,
  DEFAULT_APPLICATION,
  FEATURE_LABELS,
  NUMERIC_RANGES,
  SENSITIVE_FIELDS,
  displayValue,
  formatValue,
  optionSets,
} from "../creditFeatures";

const steps = [
  { title: "Applicant", fields: ["employment", "job", "housing", "num_dependents", "own_telephone", "residence_since"] },
  { title: "Finances", fields: ["checking_status", "savings_status", "existing_credits", "installment_rate", "other_payment_plans", "property_magnitude"] },
  { title: "Loan", fields: ["credit_amount", "duration", "purpose", "credit_history", "other_parties"] },
  { title: "Review", fields: [] },
];

const HELP = {
  installment_rate: "Share of disposable income, coded 1 to 4 as in the source data",
  existing_credits: "Number of credits already held at this bank",
};

export default function ApplicationForm() {
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [form, setForm] = useState(DEFAULT_APPLICATION);
  const [audit, setAudit] = useState({ age: "", personal_status: "", foreign_worker: "" });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const setValue = (field, value) => setForm((current) => ({ ...current, [field]: value }));
  const current = steps[step];
  const reviewFields = steps.slice(0, 3).flatMap((item) => item.fields);

  const submit = async () => {
    setLoading(true);
    setError("");
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);
    // Fairness-monitoring fields are sent only when the applicant chose to give them.
    const payload = { ...form };
    SENSITIVE_FIELDS.forEach((field) => {
      if (audit[field] !== "") payload[field] = field === "age" ? Number(audit[field]) : audit[field];
    });
    try {
      const { data } = await api.post("/ml/predict", payload);
      if (data.application_id) navigate(`/applications/${data.application_id}`);
      else navigate("/applications/unsaved", { state: { prediction: data } });
    } catch (err) {
      const fieldErrors = err.response?.data?.field_errors;
      if (fieldErrors) {
        setError(Object.entries(fieldErrors).map(([field, messages]) => `${FEATURE_LABELS[field] || field}: ${[].concat(messages).join(", ")}`).join(" | "));
      } else {
        setError(err.response?.data?.error || "Could not score this application. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const fieldControl = (field) => {
    if (optionSets[field]) {
      return (
        <select value={form[field]} onChange={(e) => setValue(field, e.target.value)} className="ci-input mt-2">
          {optionSets[field].map((option) => <option key={option} value={option}>{displayValue(field, option)}</option>)}
        </select>
      );
    }
    const [min, max, stepSize] = NUMERIC_RANGES[field];
    return (
      <div className="mt-2 rounded-lg border border-[#E5E5E5] bg-white p-3">
        <input type="range" min={min} max={max} step={stepSize} value={form[field]} onChange={(e) => setValue(field, Number(e.target.value))} className="w-full accent-[#111111]" />
        <p className="mt-1 text-sm font-semibold text-[#111111]">{formatValue(field, form[field])}</p>
      </div>
    );
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="ci-page-title">New application</h1>
        <p className="mt-1 text-sm text-[#737373]">Enter the applicant's details. Both models score it and the app explains why.</p>
        <div className="mt-5 grid gap-2 sm:grid-cols-4">
          {steps.map((item, index) => (
            <div key={item.title} className={`rounded-lg border px-3 py-2 text-sm ${index === step ? "border-[#111111] bg-white text-[#111111]" : "border-[#E5E5E5] bg-[#FFFCF7] text-[#737373]"}`}>
              <span className="text-xs text-[#737373]">Step {index + 1}</span>
              <p className="font-medium">{item.title}</p>
            </div>
          ))}
        </div>
      </div>

      <section className="ci-panel p-6">
        {step < 3 ? (
          <div className="grid gap-5 md:grid-cols-2">
            {current.fields.map((field) => (
              <label key={field} className="text-sm font-semibold text-[#404040]">
                {FEATURE_LABELS[field]}
                {fieldControl(field)}
                {HELP[field] && <span className="mt-1 block text-xs font-normal text-[#737373]">{HELP[field]}</span>}
              </label>
            ))}
            {step === 2 && <p className="text-xs text-[#737373] md:col-span-2">{CURRENCY_NOTE}</p>}
          </div>
        ) : (
          <div>
            <h2 className="text-base font-semibold text-[#111111]">Review application</h2>
            <div className="mt-4 grid gap-x-8 md:grid-cols-2">
              {reviewFields.map((field) => (
                <div key={field} className="flex items-center justify-between gap-4 border-b border-[#F7F5F0] py-3 text-sm">
                  <span className="text-[#737373]">{FEATURE_LABELS[field]}</span>
                  <span className="text-right font-medium text-[#111111]">{formatValue(field, form[field])}</span>
                </div>
              ))}
            </div>

            <div className="mt-6 rounded-lg border border-[#E5E5E5] bg-[#FFFCF7] p-4">
              <h3 className="text-sm font-semibold text-[#111111]">Fairness monitoring (optional)</h3>
              <p className="mt-1 text-xs leading-5 text-[#737373]">
                These three fields are never used to score or explain a decision. They are stored only so outcomes can be audited for bias across groups. Leave them blank to skip.
              </p>
              <div className="mt-4 grid gap-4 md:grid-cols-3">
                <label className="text-sm font-medium text-[#404040]">
                  {FEATURE_LABELS.age}
                  <input type="number" min="18" max="100" value={audit.age} onChange={(e) => setAudit((a) => ({ ...a, age: e.target.value }))} className="ci-input mt-2" placeholder="Prefer not to say" />
                </label>
                {["personal_status", "foreign_worker"].map((field) => (
                  <label key={field} className="text-sm font-medium text-[#404040]">
                    {FEATURE_LABELS[field]}
                    <select value={audit[field]} onChange={(e) => setAudit((a) => ({ ...a, [field]: e.target.value }))} className="ci-input mt-2">
                      <option value="">Prefer not to say</option>
                      {optionSets[field].map((option) => <option key={option} value={option}>{displayValue(field, option)}</option>)}
                    </select>
                  </label>
                ))}
              </div>
            </div>
          </div>
        )}
        {error && <p role="alert" className="mt-4 rounded-lg border border-[#F3C6C3] bg-[#FBECEB] p-3 text-sm font-medium text-[#B91C1C]">{error}</p>}
        <div className="mt-6 flex justify-between">
          <button disabled={step === 0} onClick={() => setStep((value) => value - 1)} className="ci-button-secondary disabled:opacity-40">Previous</button>
          {step < 3 ? (
            <button onClick={() => setStep((value) => value + 1)} className="ci-button">Next</button>
          ) : (
            <button onClick={submit} disabled={loading} className="ci-button disabled:opacity-60">{loading ? "Scoring..." : "Score application"}</button>
          )}
        </div>
      </section>
    </div>
  );
}
