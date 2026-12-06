import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, CheckCircle, MessageSquare, Sliders } from "lucide-react";

import { api, setAuthToken } from "../api";
import { FEATURE_LABELS, SENSITIVE_FIELDS, formatValue, percent } from "../creditFeatures";
import Badge from "../components/ui/Badge";
import ModelCard from "../components/ui/ModelCard";
import SHAPChart from "../components/ui/SHAPChart";

export default function ApplicationDecision() {
  const { id } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const unsaved = id === "unsaved";
  const [data, setData] = useState(unsaved ? location.state?.prediction || null : null);
  const [loading, setLoading] = useState(!unsaved);
  const [error, setError] = useState("");

  useEffect(() => {
    if (unsaved) return;
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);
    setLoading(true);
    setError("");
    api.get(`/ml/applications/${id}`)
      .then((res) => setData(res.data))
      .catch((err) => setError(err.response?.status === 404 ? "This application was not found." : "Could not load this application. Please go back and open it again."))
      .finally(() => setLoading(false));
  }, [id, unsaved]);

  if (loading) return <div className="ci-panel text-[13px] text-[#737373]">Loading decision report...</div>;
  if (!data) {
    return (
      <div className="ci-panel">
        <p className="text-[13px] text-[#111111]">{error || "This decision report is no longer available. Score the application again."}</p>
        <button onClick={() => navigate("/applications")} className="ci-button-secondary mt-4"><ArrowLeft className="h-[15px] w-[15px]" />Back to applications</button>
      </div>
    );
  }

  const champion = data.champion;
  const challenger = champion === "lr" ? "rf" : "lr";
  const decider = data[champion];
  const approved = data.final_decision === "approved";
  const input = data.input_summary || {};
  const auditFields = SENSITIVE_FIELDS.filter((field) => input[field] !== undefined && input[field] !== null);
  const scoringEntries = Object.entries(input).filter(([field]) => !SENSITIVE_FIELDS.includes(field));
  const factors = (decider.shap_reasons || []).filter((reason) => (approved ? reason.direction === "positive" : reason.direction === "negative")).slice(0, 3);
  const costRatio = data.policy ? Math.round(data.policy.cost_missed_default / data.policy.cost_wrong_rejection) : null;

  const openAdvisor = () => navigate(unsaved ? "/assistant" : `/assistant?application_id=${id}`);
  const openSimulation = () => {
    localStorage.setItem("creditiq_simulation_input", JSON.stringify(input));
    navigate("/simulation");
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="ci-page-title">Decision report</h1>
          <p className="mt-1 text-[13px] text-[#737373]">
            {unsaved ? "Not saved" : `Application #${id}`} | {new Date(data.created_at || Date.now()).toLocaleDateString()}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={data.consensus ? "info" : "pending"}>{data.consensus ? "Both models agree" : "Models disagree"}</Badge>
          <Badge tone={approved ? "approved" : "rejected"}>{data.final_decision}</Badge>
        </div>
      </header>

      <div className={`rounded-lg border p-5 ${approved ? "border-[#BFE2C2] bg-[#EEF6EE] text-[#15803D]" : "border-[#F3C6C3] bg-[#FBECEB] text-[#B91C1C]"}`}>
        <div className="flex items-center gap-3">
          {approved ? <CheckCircle className="h-6 w-6" /> : <AlertCircle className="h-6 w-6" />}
          <p className="text-[28px] font-semibold">{approved ? "Approved" : "Rejected"}</p>
        </div>
        <p className="mt-2 text-[13px] text-[#404040]">
          {decider.model_name} decides: estimated default risk is {percent(decider.bad_probability, 1)} and the cut-off is {percent(decider.threshold)}.
        </p>
      </div>

      {data.needs_review && (
        <div className="rounded-lg border border-[#F3DDB2] bg-[#FDF3E6] p-4 text-[13px] text-[#8A4B08]">
          <p className="font-semibold">Manual review recommended</p>
          <p className="mt-1">
            {data.lr.model_name} says {data.lr.decision} and {data.rf.model_name} says {data.rf.decision}. When the two disagree the application is flagged for a person to check. The decision above is the {decider.model_name} result.
          </p>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-5">
        <main className="space-y-6 lg:col-span-3">
          <section className="ci-panel">
            <h2 className="ci-section-title">Model comparison</h2>
            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <ModelCard result={decider} role="decides" />
              <ModelCard result={data[challenger]} role="check" />
            </div>
            {costRatio && (
              <p className="mt-4 text-[12px] leading-5 text-[#737373]">
                The cut-off is low on purpose. Approving someone who then defaults is assumed to cost {costRatio}x as much as rejecting someone who would have repaid, so the cut-off sits where the expected cost is lowest. See Analytics for how it was chosen.
              </p>
            )}
          </section>

          <section className="grid gap-4 md:grid-cols-2">
            {[champion, challenger].map((kind) => (
              <div key={kind} className="ci-panel">
                <h2 className="ci-section-title">{data[kind].model_name}: why</h2>
                <div className="mt-4"><SHAPChart features={data[kind].shap_reasons || []} /></div>
              </div>
            ))}
          </section>
          <p className="text-[11px] text-[#737373]">
            Bars are SHAP values: how much each field moved this applicant's default-risk score. <span className="font-medium text-[#DC2626]">Red</span> raises risk (toward rejection), <span className="font-medium text-[#1F9D45]">green</span> lowers it.
          </p>
        </main>

        <aside className="space-y-6 lg:col-span-2">
          <section className="ci-panel">
            <h2 className="ci-section-title">{approved ? "What helped this application" : "What raised the risk most"}</h2>
            {factors.length ? (
              <div className="mt-4 space-y-3">
                {factors.map((item) => (
                  <div key={item.feature} className="flex gap-3 text-[13px] text-[#111111]">
                    {approved ? <CheckCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#1F9D45]" /> : <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" />}
                    <p><span className="font-medium">{item.label}</span>: {formatValue(item.feature, input[item.feature])}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-3 text-[13px] text-[#737373]">No single factor stands out for this application.</p>
            )}
            <p className="mt-4 text-[12px] leading-5 text-[#737373]">Use the what-if simulator to see how changing the amount, duration or account status moves the risk.</p>
          </section>

          <section className="ci-panel">
            <h2 className="ci-section-title">Application summary</h2>
            <div className="mt-3 divide-y divide-[#F7F5F0]">
              {scoringEntries.map(([key, value]) => (
                <div key={key} className="grid grid-cols-2 gap-4 py-2 text-[13px]">
                  <span className="text-[#737373]">{FEATURE_LABELS[key] || key}</span>
                  <span className="text-right font-medium text-[#111111]">{formatValue(key, value)}</span>
                </div>
              ))}
            </div>
            {auditFields.length > 0 && (
              <div className="mt-4 rounded-lg bg-[#FFFCF7] p-3">
                <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#737373]">Fairness monitoring only</p>
                <p className="mt-1 text-[11px] text-[#737373]">Not used for this decision.</p>
                {auditFields.map((key) => (
                  <div key={key} className="mt-2 grid grid-cols-2 gap-4 text-[13px]">
                    <span className="text-[#737373]">{FEATURE_LABELS[key]}</span>
                    <span className="text-right font-medium text-[#111111]">{formatValue(key, input[key])}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </aside>
      </div>

      <div className="flex flex-wrap gap-3">
        <button onClick={() => navigate("/applications")} className="ci-button-secondary"><ArrowLeft className="h-[15px] w-[15px]" />Back to applications</button>
        <button onClick={openSimulation} className="ci-button"><Sliders className="h-[15px] w-[15px]" />Run what-if simulation</button>
        {!unsaved && <button onClick={openAdvisor} className="ci-button"><MessageSquare className="h-[15px] w-[15px]" />Ask the advisor</button>}
      </div>
    </div>
  );
}
