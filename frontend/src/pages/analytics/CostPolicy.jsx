import { useEffect, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { api } from "../../api";
import { percent } from "../../creditFeatures";
import { MODEL_COLORS, MODEL_TEXT_COLORS, SERVED_MODELS } from "./shared";
import { legendLabel } from "./legend";

const panel = "rounded-lg border border-[#E5E5E5] bg-white p-5";

function CostInput({ label, value, onChange }) {
  return (
    <label className="block text-sm font-medium text-[#404040]">
      {label}
      <input type="number" min="0.1" max="1000" step="0.5" value={value} onChange={(e) => onChange(e.target.value)} className="ci-input mt-2 w-36" />
    </label>
  );
}

export default function CostPolicy({ metrics }) {
  const defaults = metrics.policy.cost_matrix;
  const [missed, setMissed] = useState(String(defaults.approved_but_defaults));
  const [rejected, setRejected] = useState(String(defaults.rejected_but_would_repay));
  const [impact, setImpact] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const fn = Number(missed);
    const fp = Number(rejected);
    if (!(fn > 0 && fp > 0)) {
      setError("Costs must be positive numbers.");
      return undefined;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      api.get("/ml/business-impact", { params: { cost_missed_default: fn, cost_wrong_rejection: fp } })
        .then((res) => { if (!cancelled) { setImpact(res.data); setError(""); } })
        .catch((err) => { if (!cancelled) setError(err.response?.data?.error || "Could not compute the cost policy."); });
    }, 300);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [missed, rejected]);

  const reset = () => {
    setMissed(String(defaults.approved_but_defaults));
    setRejected(String(defaults.rejected_but_would_repay));
  };

  return (
    <div className="space-y-5">
      <section className={panel}>
        <h2 className="text-base font-semibold text-[#111111]">How the cut-off is chosen</h2>
        <p className="mt-2 text-sm leading-6 text-[#404040]">
          A model gives each applicant a default risk. The bank still has to pick the risk above which it says no. A mistake in either direction costs money, but not the same amount: the UCI German Credit documentation puts approving a defaulter at {defaults.approved_but_defaults} times the cost of rejecting a good customer.
          Change the two costs below and the best cut-off is recomputed from the training predictions, then judged on the held-out applicants.
        </p>
        <div className="mt-4 flex flex-wrap items-end gap-5">
          <CostInput label="Cost of approving a defaulter" value={missed} onChange={setMissed} />
          <CostInput label="Cost of rejecting a good customer" value={rejected} onChange={setRejected} />
          <button className="ci-button-secondary" onClick={reset}>Reset to {defaults.approved_but_defaults}:{defaults.rejected_but_would_repay}</button>
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-[#B91C1C]">{error}</p>}
      </section>

      {impact && (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            {SERVED_MODELS.map((kind) => {
              const m = impact.models[kind];
              const saving = m.at_0_5.cost - m.at_optimal.cost;
              return (
                <section key={kind} className={panel}>
                  <h3 className="font-semibold" style={{ color: MODEL_TEXT_COLORS[kind] }}>{m.model_name}{kind === impact.champion ? " (decides)" : ""}</h3>
                  <dl className="mt-3 space-y-2 text-sm">
                    <div className="flex justify-between"><dt className="text-[#737373]">Chosen cut-off</dt><dd className="font-semibold">{percent(m.optimal_threshold)}</dd></div>
                    <div className="flex justify-between"><dt className="text-[#737373]">Approved</dt><dd>{percent(m.at_optimal.approval_rate)}</dd></div>
                    <div className="flex justify-between"><dt className="text-[#737373]">Defaulters let through</dt><dd>{m.at_optimal.missed_defaults}</dd></div>
                    <div className="flex justify-between"><dt className="text-[#737373]">Good customers rejected</dt><dd>{m.at_optimal.wrongly_rejected}</dd></div>
                    <div className="flex justify-between border-t border-[#F7F5F0] pt-2"><dt className="text-[#737373]">Cost at chosen cut-off</dt><dd className="font-semibold">{m.at_optimal.cost}</dd></div>
                    <div className="flex justify-between"><dt className="text-[#737373]">Cost at the usual 50% cut-off</dt><dd>{m.at_0_5.cost}</dd></div>
                    <div className="flex justify-between"><dt className="text-[#737373]">Saved by not using 50%</dt><dd className="font-semibold">{saving}</dd></div>
                  </dl>
                </section>
              );
            })}
          </div>

          <section className={panel}>
            <h3 className="font-semibold text-[#111111]">Cost on the {impact.test_rows} held-out applicants ({impact.test_defaults} defaulters)</h3>
            <ResponsiveContainer width="100%" height={340}>
              <LineChart>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" dataKey="threshold" domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} label={{ value: "Cut-off: reject when default risk is at or above", position: "insideBottom", offset: -4, fontSize: 12 }} />
                <YAxis type="number" dataKey="cost" label={{ value: "Total cost (units)", angle: -90, position: "insideLeft", fontSize: 12 }} />
                <Tooltip formatter={(v) => Number(v).toFixed(0)} labelFormatter={(v) => `Cut-off ${percent(v)}`} />
                <Legend verticalAlign="top" formatter={legendLabel} />
                {SERVED_MODELS.map((kind) => (
                  <Line key={kind} data={impact.models[kind].curve} dataKey="cost" name={impact.models[kind].model_name} stroke={MODEL_COLORS[kind]} strokeWidth={2.5} dot={false} isAnimationActive={false} />
                ))}
                {SERVED_MODELS.map((kind) => (
                  <ReferenceDot key={`${kind}-best`} x={impact.models[kind].optimal_threshold} y={impact.models[kind].at_optimal.cost} r={6} fill={MODEL_COLORS[kind]} stroke="#fff" />
                ))}
              </LineChart>
            </ResponsiveContainer>
            <p className="mt-3 text-xs leading-5 text-[#737373]">
              Dots mark the cut-off chosen from the training predictions. Costs are in relative units: multiply by your own loss per unit to get money.
              The cut-off is deliberately not tuned on these held-out applicants, so the curve's lowest point can sit elsewhere; with only {impact.test_rows} rows it is noisy, and choosing the cut-off by looking at it would flatter the result.
            </p>
          </section>
        </>
      )}
    </div>
  );
}
