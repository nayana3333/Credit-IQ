import { useEffect, useState } from "react";

import { api, setAuthToken } from "../api";
import CostPolicy from "./analytics/CostPolicy";
import Fairness from "./analytics/Fairness";
import { Calibration, Drivers, Errors, ModelComparison, RocCurves } from "./analytics/ModelTabs";

const TABS = [
  ["models", "Models"],
  ["roc", "ROC curves"],
  ["errors", "Errors at the cut-off"],
  ["drivers", "What drives scores"],
  ["calibration", "Calibration"],
  ["cost", "Cost policy"],
  ["fairness", "Fairness"],
];

export default function Analytics() {
  const [tab, setTab] = useState("models");
  const [metrics, setMetrics] = useState(null);
  const [fairness, setFairness] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);
    Promise.allSettled([api.get("/ml/metrics"), api.get("/ml/fairness")]).then(([m, f]) => {
      if (m.status === "fulfilled") setMetrics(m.value.data);
      else setError("Could not load the model results. Please refresh in a moment.");
      if (f.status === "fulfilled") setFairness(f.value.data);
      setLoading(false);
    });
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#111111]">Analytics</h1>
        <p className="mt-1 text-sm text-[#737373]">
          How the models were built and judged. Every number here is read from the training run, not typed in.
          {metrics && ` Data: ${metrics.dataset.name}, ${metrics.dataset.rows} applicants, ${metrics.dataset.test_rows} held out for testing.`}
        </p>
      </div>

      {loading && <div className="h-72 animate-pulse rounded-lg bg-[#F7F5F0]" />}
      {!loading && error && <p role="alert" className="rounded-lg border border-[#F3C6C3] bg-[#FBECEB] p-3 text-sm text-[#B91C1C]">{error}</p>}

      {!loading && metrics && (
        <>
          <div className="flex flex-wrap gap-2" role="tablist">
            {TABS.map(([key, label]) => (
              <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)} className={`rounded-lg px-4 py-2 text-sm font-semibold ${tab === key ? "bg-[#111111] text-white" : "border border-[#E5E5E5] bg-white text-[#525252]"}`}>
                {label}
              </button>
            ))}
          </div>

          {tab === "models" && <ModelComparison metrics={metrics} />}
          {tab === "roc" && <RocCurves metrics={metrics} />}
          {tab === "errors" && <Errors metrics={metrics} />}
          {tab === "drivers" && <Drivers metrics={metrics} />}
          {tab === "calibration" && <Calibration metrics={metrics} />}
          {tab === "cost" && <CostPolicy metrics={metrics} />}
          {tab === "fairness" && <Fairness fairness={fairness} />}
        </>
      )}
    </div>
  );
}
