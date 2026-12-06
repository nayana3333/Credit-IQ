import { useEffect, useState } from "react";
import { BarChart3, CheckCircle, RotateCcw, XCircle } from "lucide-react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { legendLabel } from "./analytics/legend";

import { api, setAuthToken } from "../api";
import { DEFAULT_APPLICATION, FEATURE_LABELS, NUMERIC_RANGES, SCORING_FIELDS, displayValue, formatValue, optionSets, percent } from "../creditFeatures";
import ModelCard from "../components/ui/ModelCard";
import SHAPChart from "../components/ui/SHAPChart";

const SLIDERS = ["credit_amount", "duration", "installment_rate"];
const SELECTS = ["checking_status", "savings_status", "credit_history", "purpose", "employment"];

// Values to sweep when the chart varies one field.
const SWEEPS = {
  credit_amount: [500, 1000, 2000, 3000, 5000, 7500, 10000, 14000, 18000],
  duration: [6, 12, 18, 24, 36, 48, 60, 72],
  installment_rate: [1, 2, 3, 4],
};

function startingForm() {
  // The decision page hands over the application it came from; use it once.
  try {
    const stored = JSON.parse(localStorage.getItem("creditiq_simulation_input"));
    localStorage.removeItem("creditiq_simulation_input");
    if (stored) {
      const scoring = Object.fromEntries(SCORING_FIELDS.filter((f) => stored[f] !== undefined).map((f) => [f, stored[f]]));
      return { ...DEFAULT_APPLICATION, ...scoring };
    }
  } catch {
    // fall through to the defaults
  }
  return DEFAULT_APPLICATION;
}

export default function Simulation() {
  const [form, setForm] = useState(startingForm);
  const [result, setResult] = useState(null);
  const [varyField, setVaryField] = useState("credit_amount");
  const [series, setSeries] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const update = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  // Re-score a moment after the last change. save=false keeps experiments out of the applications list.
  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);
    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const [prediction, sweep] = await Promise.all([
          api.post("/ml/predict?save=false", form),
          api.post("/ml/simulate", { ...form, vary_field: varyField, vary_range: SWEEPS[varyField] }),
        ]);
        if (cancelled) return;
        setResult(prediction.data);
        setSeries(sweep.data);
        setError("");
      } catch (err) {
        if (!cancelled) setError(err.response?.data?.error || "Could not score this scenario.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [form, varyField]);

  const champion = result?.champion;
  const challenger = champion === "lr" ? "rf" : "lr";
  const final = result?.final_decision;
  const decider = result?.[champion];
  const approved = final === "approved";

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <section className="ci-panel min-w-0 lg:col-span-2">
        <h1 className="ci-page-title">What-if simulator</h1>
        <p className="mt-1 text-[13px] text-[#737373]">Change the loan and see how the default risk moves. Nothing here is saved.</p>
        <div className="mt-6 space-y-5">
          {SLIDERS.map((field) => {
            const [min, max, step] = NUMERIC_RANGES[field];
            return (
              <label key={field} className="block">
                <div className="mb-2 flex justify-between text-[13px]">
                  <span className="font-medium text-[#111111]">{FEATURE_LABELS[field]}</span>
                  <span className="text-[#737373]">{formatValue(field, form[field])}</span>
                </div>
                <input type="range" min={min} max={max} step={step} value={form[field]} onChange={(e) => update(field, Number(e.target.value))} className="w-full accent-[#111111]" />
              </label>
            );
          })}
          {SELECTS.map((field) => (
            <label key={field} className="block text-[13px] font-medium text-[#111111]">
              {FEATURE_LABELS[field]}
              <select value={form[field]} onChange={(e) => update(field, e.target.value)} className="ci-input mt-2">
                {optionSets[field].map((option) => <option key={option} value={option}>{displayValue(field, option)}</option>)}
              </select>
            </label>
          ))}
          <button onClick={() => setForm(DEFAULT_APPLICATION)} className="ci-button-secondary"><RotateCcw className="h-[15px] w-[15px]" />Reset</button>
          <p className="text-[11px] leading-5 text-[#737373]">Age, sex and nationality are not inputs to the models, so they are not here.</p>
        </div>
      </section>

      <section className="min-w-0 space-y-6 lg:col-span-3">
        {error && <p role="alert" className="rounded-lg border border-[#F3C6C3] bg-[#FBECEB] p-3 text-[13px] text-[#B91C1C]">{error}</p>}

        <div className="ci-panel text-center">
          <div className={`mx-auto flex h-20 w-20 items-center justify-center rounded-full ${!result ? "bg-[#F7F5F0] text-[#737373]" : approved ? "bg-[#EEF6EE] text-[#15803D]" : "bg-[#FBECEB] text-[#B91C1C]"}`}>
            {approved ? <CheckCircle className="h-8 w-8" /> : <XCircle className="h-8 w-8" />}
          </div>
          <p className="mt-3 text-[20px] font-medium capitalize text-[#111111]">{final || (loading ? "Scoring..." : "-")}</p>
          {decider && <p className="mt-1 text-[13px] text-[#737373]">{decider.model_name}: default risk {percent(decider.bad_probability, 1)} against a {percent(decider.threshold)} cut-off{result.needs_review ? ". The models disagree, so a person should review it." : ""}</p>}
        </div>

        {result && (
          <div className="grid gap-4 md:grid-cols-2">
            <ModelCard result={result[champion]} role="decides" />
            <ModelCard result={result[challenger]} role="check" />
          </div>
        )}

        <div className="ci-panel">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-[13px] font-medium text-[#111111]"><BarChart3 className="h-4 w-4" />Default risk as one field changes</h2>
            <select value={varyField} onChange={(e) => setVaryField(e.target.value)} className="min-w-0 max-w-full rounded-lg border border-[#E5E5E5] px-3 py-2 text-sm" aria-label="Field to vary">
              {SLIDERS.map((field) => <option key={field} value={field}>Vary: {FEATURE_LABELS[field]}</option>)}
            </select>
          </div>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={series}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="value" />
              <YAxis domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
              <Tooltip formatter={(v) => percent(v, 1)} labelFormatter={(v) => `${FEATURE_LABELS[varyField]}: ${v}`} />
              <Legend formatter={legendLabel} />
              <Line name="Logistic Regression" dataKey="lr_bad_probability" stroke="#2563EB" strokeWidth={3} dot={false} />
              <Line name="Random Forest" dataKey="rf_bad_probability" stroke="#F97316" strokeWidth={3} dot={false} />
              {result && <ReferenceLine y={result.lr.threshold} stroke="#2563EB" strokeDasharray="4 4" label={{ value: "LR cut-off", position: "insideTopRight", fontSize: 10, fill: "#2563EB" }} />}
              {result && <ReferenceLine y={result.rf.threshold} stroke="#F97316" strokeDasharray="4 4" label={{ value: "RF cut-off", position: "insideBottomRight", fontSize: 10, fill: "#C2410C" }} />}
            </LineChart>
          </ResponsiveContainer>
          <p className="mt-2 text-[11px] text-[#737373]">A line above its dashed cut-off means that model would reject at that value.</p>
        </div>

        {decider && (
          <div className="ci-panel">
            <h2 className="ci-section-title">Main factors for this scenario</h2>
            <div className="mt-4"><SHAPChart features={decider.shap_reasons} /></div>
          </div>
        )}
      </section>
    </div>
  );
}
