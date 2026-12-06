import { useEffect, useMemo, useState } from "react";
import { Eye, FileText, Plus, Search } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { api, setAuthToken } from "../api";
import { displayValue, money, percent } from "../creditFeatures";
import Badge from "../components/ui/Badge";
import EmptyState from "../components/ui/EmptyState";
import LoadingSkeleton from "../components/ui/LoadingSkeleton";
import MetricCard from "../components/ui/MetricCard";
import PageHeader from "../components/ui/PageHeader";

export default function Applications() {
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const navigate = useNavigate();

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);
    api.get("/ml/applications")
      .then(({ data }) => setApplications(data))
      .catch(() => setError("Could not load your applications. Please refresh in a moment."))
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return applications.filter((item) => {
      const searchable = [item.id, displayValue("purpose", item.purpose), item.credit_amount, item.duration, item.final_decision].join(" ").toLowerCase();
      const matchesQuery = !needle || searchable.includes(needle);
      const matchesFilter = filter === "all" || (filter === "review" ? item.needs_review : item.final_decision === filter);
      return matchesQuery && matchesFilter;
    });
  }, [applications, query, filter]);

  const counts = useMemo(
    () => ({
      approved: applications.filter((item) => item.final_decision === "approved").length,
      review: applications.filter((item) => item.needs_review).length,
    }),
    [applications]
  );

  const newApplication = <button className="ci-button" onClick={() => navigate("/applications/new")}><Plus size={15} />New application</button>;

  return (
    <div className="space-y-5">
      <PageHeader title="Applications" subtitle="Every application you have scored, with both models' verdicts." action={newApplication} />

      <div className="grid gap-3 md:grid-cols-3">
        <MetricCard label="Total applications" value={applications.length} accent="#2554C7" />
        <MetricCard label="Approved" value={counts.approved} accent="#1F9D45" />
        <MetricCard label="Flagged for review" value={counts.review} sub="Models disagree" accent="#D97706" />
      </div>

      <section className="ci-panel">
        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative max-w-md flex-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#737373]" />
            <input className="ci-input pl-9" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search by ID, purpose, amount, decision" />
          </div>
          <select className="ci-input w-full lg:w-48" value={filter} onChange={(event) => setFilter(event.target.value)}>
            <option value="all">All decisions</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="review">Flagged for review</option>
          </select>
        </div>

        {error && <p role="alert" className="mb-4 rounded-lg border border-[#F3C6C3] bg-[#FBECEB] p-3 text-[13px] text-[#B91C1C]">{error}</p>}

        {loading ? (
          <LoadingSkeleton rows={6} />
        ) : filtered.length === 0 ? (
          <EmptyState icon={FileText} title="No applications found" subtitle="Change the filters or score a new application." action={newApplication} />
        ) : (
          <div className="overflow-x-auto">
            <table className="ci-table min-w-[960px]">
              <thead>
                <tr>
                  <th>Application</th>
                  <th>Amount</th>
                  <th>Duration</th>
                  <th>Purpose</th>
                  <th>Default risk (LR / RF)</th>
                  <th>Decision</th>
                  <th>Review</th>
                  <th>Date</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((item) => (
                  <tr key={item.id}>
                    <td className="font-medium">#{String(item.id).padStart(4, "0")}</td>
                    <td className="font-medium">{money(item.credit_amount)}</td>
                    <td>{item.duration} months</td>
                    <td>{displayValue("purpose", item.purpose)}</td>
                    <td>{percent(item.lr_bad_prob)} / {percent(item.rf_bad_prob)}</td>
                    <td><Badge tone={item.final_decision === "approved" ? "approved" : "rejected"}>{item.final_decision}</Badge></td>
                    <td>{item.needs_review ? <Badge tone="pending">Review</Badge> : <span className="text-[#737373]">-</span>}</td>
                    <td>{item.created_at ? new Date(item.created_at).toLocaleDateString() : "-"}</td>
                    <td className="text-right"><button className="ci-button-secondary inline-flex" onClick={() => navigate(`/applications/${item.id}`)}><Eye size={14} />View</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
