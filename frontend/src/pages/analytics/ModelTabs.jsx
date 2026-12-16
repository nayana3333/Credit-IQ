import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { FEATURE_LABELS, percent } from "../../creditFeatures";
import { MODEL_COLORS, MODEL_TEXT_COLORS, SERVED_MODELS, fixed, roleOf } from "./shared";
import { legendLabel } from "./legend";

const panel = "rounded-lg border border-[#E5E5E5] bg-white p-5";
const kindsIn = (models) => ["lr", "rf", "xgb"].filter((kind) => models[kind]);

function Note({ children }) {
  return <p className="mt-3 text-xs leading-5 text-[#737373]">{children}</p>;
}

export function ModelComparison({ metrics }) {
  const { models, comparison, policy, dataset } = metrics;
  const champion = policy.champion;
  const challenger = policy.challenger;
  const [lo, hi] = comparison.cv_cost_rf_minus_lr.ci95;
  const xgb = comparison.cv_cost_xgb_minus_champion;
  const intervals = kindsIn(models).map((kind) => models[kind].test_auc_ci95);
  const intervalsOverlap = Math.max(...intervals.map((i) => i[0])) <= Math.min(...intervals.map((i) => i[1]));

  return (
    <div className="space-y-5">
      <section className={panel}>
        <h2 className="text-base font-semibold text-[#111111]">Why {models[champion].name} makes the decisions</h2>
        <p className="mt-2 text-sm leading-6 text-[#404040]">
          Rule: {comparison.champion_rule}. The cost of Random Forest minus Logistic Regression across the training folds is{" "}
          <strong>{comparison.cv_cost_rf_minus_lr.observed}</strong> (95% interval {lo.toFixed(0)} to {hi.toFixed(0)}).
          {lo < 0 && hi > 0
            ? " The interval includes zero, so there is no evidence the forest is better. The simpler, easier-to-explain model decides and the forest cross-checks it."
            : hi < 0
              ? " The forest is clearly cheaper, so it decides."
              : " The forest is clearly more expensive, so the simpler model decides."}
        </p>
        <p className="mt-3 text-sm leading-6 text-[#404040]">
          XGBoost is trained as a benchmark and is not served. Its cost is {Math.abs(xgb.observed)} {xgb.observed < 0 ? "lower" : "higher"} than the deciding model (95% interval {xgb.ci95[0].toFixed(0)} to {xgb.ci95[1].toFixed(0)}),
          {xgb.ci95[0] < 0 && xgb.ci95[1] > 0 ? " which includes zero, so it is not shown to be better either." : "."}
        </p>
      </section>

      <section className="overflow-x-auto rounded-lg border border-[#E5E5E5] bg-white">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="bg-[#FFFCF7] text-left text-[#737373]">
            <tr>
              <th className="p-3">Model</th>
              <th>Role</th>
              <th>Test ROC-AUC (95% interval)</th>
              <th>Cross-validated AUC</th>
              <th>Brier score</th>
              <th>Cross-validated cost</th>
              <th>Cut-off</th>
            </tr>
          </thead>
          <tbody>
            {kindsIn(models).map((kind, index) => {
              const m = models[kind];
              return (
                <tr key={kind} className={index % 2 ? "bg-[#FFFCF7]" : "bg-white"}>
                  <td className="p-3 font-semibold" style={{ color: MODEL_TEXT_COLORS[kind] }}>{m.name}</td>
                  <td>{roleOf(kind, champion)}</td>
                  <td>{fixed(m.test_auc)} ({fixed(m.test_auc_ci95[0], 2)} to {fixed(m.test_auc_ci95[1], 2)})</td>
                  <td>{fixed(m.cv_auc)}</td>
                  <td>{fixed(m.brier)}</td>
                  <td>{m.cv_cost}</td>
                  <td>{percent(m.threshold)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div className="border-t border-[#F7F5F0] p-4 text-xs leading-5 text-[#737373]">
          <p>
            The held-out test set is only {dataset.test_rows} applicants, so every interval is wide.
            {intervalsOverlap ? " The models' intervals overlap, so treat gaps of a point or two in AUC as noise." : ""}
            {" "}Challenger: {models[challenger].name}. Cost is the sum over training folds with an approved defaulter costing {policy.cost_matrix.approved_but_defaults} and a rejected good customer {policy.cost_matrix.rejected_but_would_repay} (lower is better).
          </p>
        </div>
      </section>
    </div>
  );
}

const toPoints = (curve) => curve.fpr.map((x, i) => ({ fpr: x, tpr: curve.tpr[i] }));

export function RocCurves({ metrics }) {
  const { models } = metrics;
  return (
    <section className={panel}>
      <ResponsiveContainer width="100%" height={420}>
        <LineChart>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis type="number" dataKey="fpr" domain={[0, 1]} name="False positive rate" label={{ value: "Good customers rejected (false positive rate)", position: "insideBottom", offset: -4, fontSize: 12 }} />
          <YAxis type="number" dataKey="tpr" domain={[0, 1]} name="True positive rate" label={{ value: "Defaulters caught", angle: -90, position: "insideLeft", fontSize: 12 }} />
          <Tooltip formatter={(value) => Number(value).toFixed(2)} />
          <Legend verticalAlign="top" formatter={legendLabel} />
          <Line data={[{ fpr: 0, tpr: 0 }, { fpr: 1, tpr: 1 }]} dataKey="tpr" name="No skill" stroke="#9CA3AF" strokeDasharray="5 5" dot={false} isAnimationActive={false} />
          {kindsIn(models).map((kind) => (
            <Line key={kind} data={toPoints(models[kind].roc)} dataKey="tpr" name={`${models[kind].name} (AUC ${fixed(models[kind].test_auc, 2)})`} stroke={MODEL_COLORS[kind]} strokeWidth={2.5} dot={false} isAnimationActive={false} />
          ))}
        </LineChart>
      </ResponsiveContainer>
      <Note>Computed on the {metrics.dataset.test_rows} held-out applicants. A curve closer to the top-left corner ranks risky applicants above safe ones more reliably; the dashed line is a coin flip.</Note>
    </section>
  );
}

function Matrix({ title, values, subtitle }) {
  const [[tn, fp], [fn, tp]] = values;
  const cells = [
    ["Good customer, approved", tn, "bg-[#EEF6EE] text-[#15803D]"],
    ["Good customer, rejected", fp, "bg-[#FDF3E6] text-[#B45309]"],
    ["Defaulter, approved", fn, "bg-[#FBECEB] text-[#B91C1C]"],
    ["Defaulter, rejected", tp, "bg-[#EEF6EE] text-[#15803D]"],
  ];
  return (
    <div className={panel}>
      <h3 className="font-semibold text-[#111111]">{title}</h3>
      <p className="text-xs text-[#737373]">{subtitle}</p>
      <div className="mt-4 grid grid-cols-2 gap-2">
        {cells.map(([label, value, cls]) => (
          <div key={label} className={`rounded-lg p-4 text-center ${cls}`}>
            <p className="text-[11px] font-semibold">{label}</p>
            <p className="text-3xl font-semibold">{value}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Errors({ metrics }) {
  const { models, policy, dataset } = metrics;
  const kinds = kindsIn(models);
  const champion = models[policy.champion];
  const at = champion.at_policy_threshold;
  const half = champion.at_0_5;
  const defaulters = at.confusion_matrix[1][0] + at.confusion_matrix[1][1];

  return (
    <div className="space-y-5">
      <section className={panel}>
        <h2 className="text-base font-semibold text-[#111111]">The cut-off is a business choice</h2>
        <p className="mt-2 text-sm leading-6 text-[#404040]">
          At the usual 50% cut-off {champion.name} would approve {percent(half.approval_rate)} of applicants and let {half.missed_defaults} of the {defaulters} defaulters through.
          At the cost-based {percent(at.threshold)} cut-off it approves {percent(at.approval_rate)} and lets {at.missed_defaults} through, and rejects {at.wrongly_rejected - half.wrongly_rejected} more good customers to do it.
          That trade is worth making only because approving a defaulter is assumed to cost {policy.cost_matrix.approved_but_defaults}x as much as rejecting a good customer.
        </p>
      </section>

      <div className={`grid gap-5 ${kinds.length === 3 ? "lg:grid-cols-3" : "lg:grid-cols-2"}`}>
        {kinds.map((kind) => (
          <Matrix
            key={kind}
            title={`${models[kind].name}${SERVED_MODELS.includes(kind) ? "" : " (benchmark)"}`}
            subtitle={`At its ${percent(models[kind].at_policy_threshold.threshold)} cut-off, ${dataset.test_rows} test applicants`}
            values={models[kind].at_policy_threshold.confusion_matrix}
          />
        ))}
      </div>

      <section className="overflow-x-auto rounded-lg border border-[#E5E5E5] bg-white">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="bg-[#FFFCF7] text-left text-[#737373]">
            <tr><th className="p-3">Model</th><th>Cut-off</th><th>Approved</th><th>Defaulters let through</th><th>Good customers rejected</th><th>Cost</th></tr>
          </thead>
          <tbody>
            {kinds.flatMap((kind) =>
              [["at_0_5", "usual"], ["at_policy_threshold", "cost-based"]].map(([key, label]) => {
                const row = models[kind][key];
                return (
                  <tr key={`${kind}-${key}`} className={key === "at_policy_threshold" ? "bg-[#FFFCF7]" : "bg-white"}>
                    <td className="p-3 font-semibold" style={{ color: MODEL_TEXT_COLORS[kind] }}>{models[kind].name}</td>
                    <td>{percent(row.threshold)} ({label})</td>
                    <td>{percent(row.approval_rate)}</td>
                    <td>{row.missed_defaults}</td>
                    <td>{row.wrongly_rejected}</td>
                    <td className="font-semibold">{row.cost}</td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}

export function Drivers({ metrics }) {
  const { models } = metrics;
  const top = (kind) =>
    Object.entries(models[kind].importance || {})
      .sort((a, b) => b[1] - a[1])
      .slice(0, 10)
      .map(([feature, value]) => ({ feature: FEATURE_LABELS[feature] || feature, value }));
  return (
    <div className="space-y-4">
      <div className="grid gap-5 lg:grid-cols-2">
        {SERVED_MODELS.map((kind) => (
          <section key={kind} className={panel}>
            <h3 className="font-semibold text-[#111111]">{models[kind].name}</h3>
            <ResponsiveContainer width="100%" height={360}>
              <BarChart data={top(kind)} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" />
                <YAxis type="category" dataKey="feature" width={170} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(value) => Number(value).toFixed(3)} />
                <Bar dataKey="value" name="Average |SHAP|" fill={MODEL_COLORS[kind]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </section>
        ))}
      </div>
      <Note>
        Average absolute SHAP value per field over the held-out applicants: how far, on average, each field moves a score. The scale differs between the two models (log-odds for logistic regression), so compare the order, not the lengths.
        Age, sex and nationality are not model inputs and never appear here.
      </Note>
    </div>
  );
}

export function Calibration({ metrics }) {
  const { models, dataset } = metrics;
  const kinds = kindsIn(models);
  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-3">
        {kinds.map((kind) => (
          <div key={kind} className="rounded-lg border border-[#E5E5E5] bg-white p-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-[#737373]">{models[kind].name}</p>
            <p className="mt-3 text-2xl font-semibold" style={{ color: MODEL_TEXT_COLORS[kind] }}>{fixed(models[kind].brier)}</p>
            <p className="mt-1 text-xs text-[#737373]">Brier score. Lower is better; always predicting the 30% base rate scores about 0.21.</p>
          </div>
        ))}
      </div>
      <section className={panel}>
        <ResponsiveContainer width="100%" height={380}>
          <LineChart>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" dataKey="prob_pred" domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} label={{ value: "Predicted default probability", position: "insideBottom", offset: -4, fontSize: 12 }} />
            <YAxis type="number" dataKey="prob_true" domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} label={{ value: "Actual default rate", angle: -90, position: "insideLeft", fontSize: 12 }} />
            <Tooltip formatter={(value) => `${(value * 100).toFixed(1)}%`} />
            <Legend verticalAlign="top" formatter={legendLabel} />
            <Line data={[{ prob_pred: 0, prob_true: 0 }, { prob_pred: 1, prob_true: 1 }]} dataKey="prob_true" name="Perfectly calibrated" stroke="#9CA3AF" strokeDasharray="5 5" dot={false} isAnimationActive={false} />
            {kinds.map((kind) => (
              <Line key={kind} data={models[kind].calibration.prob_pred.map((x, i) => ({ prob_pred: x, prob_true: models[kind].calibration.prob_true[i] }))} dataKey="prob_true" name={models[kind].name} stroke={MODEL_COLORS[kind]} strokeWidth={2.5} dot={{ r: 4 }} isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
        <Note>
          Applicants are grouped by predicted risk and each point is the share that actually defaulted. With only {dataset.test_rows} test applicants each point averages about 40 people, so the lines are rough.
          The decision uses a cut-off chosen on the model's own scores, so what matters most is that higher scores really do default more often, not that the scores are exact probabilities.
        </Note>
      </section>
    </div>
  );
}
