import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bot, FilePlus2, LineChart, PlayCircle } from "lucide-react";

import { api, setAuthToken } from "../api";
import { displayValue, money, percent } from "../creditFeatures";
import Badge from "../components/ui/Badge";
import MetricCard from "../components/ui/MetricCard";
import ModelCard from "../components/ui/ModelCard";
import SHAPChart from "../components/ui/SHAPChart";

const actions = [
  { label: "New application", description: "Score a borrower profile with both models", icon: FilePlus2, to: "/applications/new" },
  { label: "What-if simulator", description: "See how loan terms move the default risk", icon: PlayCircle, to: "/simulation" },
  { label: "Analytics", description: "Model comparison, cost policy and fairness audit", icon: LineChart, to: "/analytics" },
  { label: "Advisor", description: "Ask why an application was decided", icon: Bot, to: "/assistant" },
];

export default function Dashboard() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [latest, setLatest] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);

    api.get("/dashboard")
      .then(({ data: dashboard }) => {
        setData(dashboard);
        const newest = dashboard.latest_application;
        if (newest?.id) {
          api.get(`/ml/applications/${newest.id}`).then((res) => setLatest(res.data)).catch(() => setLatest(null));
        }
      })
      .catch(() => setError("Could not load the dashboard. Please refresh in a moment."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-48 animate-pulse rounded-md bg-[#F7F5F0]" />
        <div className="grid gap-4 md:grid-cols-4">{Array.from({ length: 4 }).map((_, index) => <div key={index} className="h-24 animate-pulse rounded-lg bg-[#F7F5F0]" />)}</div>
        <div className="h-80 animate-pulse rounded-lg bg-[#F7F5F0]" />
      </div>
    );
  }

  if (!data) return <p role="alert" className="rounded-lg border border-[#F3C6C3] bg-[#FBECEB] p-4 text-[13px] text-[#B91C1C]">{error}</p>;

  const recent = data.recent_applications || [];
  const decider = latest?.[latest?.champion];

  return (
    <div className="space-y-5">
      <div className="border-b border-[#E5E5E5] pb-5">
        <h1 className="ci-page-title">Dashboard</h1>
        <p className="mt-1 text-[13px] text-[#737373]">
          Decisions are made by {data.champion_name} (held-out ROC-AUC {data.model_test_auc.toFixed(2)}). A second model cross-checks every one.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <MetricCard label="Applications" value={data.total_applications} accent="#2554C7" />
        <MetricCard label="Approved" value={data.approved} accent="#1F9D45" />
        <MetricCard label="Approval rate" value={percent(data.approval_rate)} accent="#2554C7" />
        <MetricCard label="Flagged for review" value={data.needs_review} sub="Models disagree" accent="#D97706" />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <section className="ci-panel lg:col-span-3">
          <div className="flex items-center justify-between">
            <h2 className="ci-section-title">Latest decision</h2>
            {latest && <Badge tone={latest.final_decision === "approved" ? "approved" : "rejected"}>{latest.final_decision}</Badge>}
          </div>
          {latest ? (
            <>
              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <ModelCard result={decider} role="decides" />
                <ModelCard result={latest[latest.champion === "lr" ? "rf" : "lr"]} role="check" />
              </div>
              <div className="mt-5">
                <p className="mb-3 text-[13px] font-medium text-[#111111]">Why: {decider.model_name}</p>
                <SHAPChart features={decider.shap_reasons || []} />
              </div>
            </>
          ) : (
            <div className="mt-4 rounded-lg bg-[#F7F5F0] p-5 text-[13px] text-[#737373]">Score an application to see both models' verdicts and the reasons here.</div>
          )}
        </section>

        <section className="ci-panel lg:col-span-2">
          <h2 className="ci-section-title">Recent applications</h2>
          <div className="mt-4 space-y-2">
            {recent.length ? recent.map((item) => (
              <button key={item.id} onClick={() => navigate(`/applications/${item.id}`)} className="flex w-full items-center justify-between rounded-lg border border-[#E5E5E5] p-3 text-left hover:bg-[#F7F5F0]">
                <div>
                  <p className="text-[13px] font-medium text-[#111111]">Application #{item.id}</p>
                  <p className="text-[11px] text-[#737373]">{money(item.amount)} | {displayValue("purpose", item.purpose)}</p>
                </div>
                <Badge tone={item.status === "approved" ? "approved" : "rejected"}>{item.status}</Badge>
              </button>
            )) : <p className="rounded-lg bg-[#F7F5F0] p-4 text-[13px] text-[#737373]">No applications yet.</p>}
          </div>
        </section>
      </div>

      <section className="ci-panel">
        <h2 className="ci-section-title">Quick actions</h2>
        <div className="mt-3 divide-y divide-[#F2F0EA]">
          {actions.map(({ label, description, icon: Icon, to }) => (
            <button key={to} onClick={() => navigate(to)} className="group flex w-full items-center gap-3 py-3 text-left transition hover:bg-[#FFFDF9]">
              <Icon className="h-4 w-4 shrink-0 text-[#737373]" />
              <span>
                <span className="block text-[13px] font-medium text-[#111111]">{label}</span>
                <span className="mt-1 block text-[12px] leading-5 text-[#737373]">{description}</span>
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
