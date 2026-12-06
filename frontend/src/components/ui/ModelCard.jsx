import { percent } from "../../creditFeatures";
import Badge from "./Badge";

const RISK_COLOR = { low: "#1F9D45", moderate: "#D97706", high: "#DC2626" };

// One model's verdict: estimated default risk against the cut-off it is judged by.
export default function ModelCard({ result, role }) {
  if (!result) return null;
  const risk = Number(result.bad_probability) || 0;
  const threshold = Number(result.threshold) || 0;
  const color = RISK_COLOR[result.risk_level] || "#737373";
  return (
    <div className={`rounded-lg border bg-white p-4 shadow-[0_1px_2px_rgba(17,17,17,0.04)] ${role === "decides" ? "border-[#2554C7]/40" : "border-[#E5E5E5]"}`}>
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-[13px] font-medium text-[#111111]">{result.model_name}</p>
          {role && <p className="text-[11px] text-[#737373]">{role === "decides" ? "Makes the decision" : "Cross-check"}</p>}
        </div>
        <Badge tone={result.decision === "approved" ? "approved" : "rejected"}>{result.decision}</Badge>
      </div>
      <p className="mt-4 text-[32px] font-semibold leading-none" style={{ color }}>{percent(risk, 1)}</p>
      <p className="mt-1 text-[11px] text-[#737373]">Estimated default risk ({result.risk_level} risk)</p>
      <div className="relative mt-4 h-2 rounded-full bg-[#F1EFE9]">
        <div className="h-full rounded-full" style={{ width: `${Math.min(risk, 1) * 100}%`, background: color }} />
        <div className="absolute -top-1 h-4 w-0.5 bg-[#111111]" style={{ left: `${Math.min(threshold, 1) * 100}%` }} title={`Cut-off ${percent(threshold)}`} />
      </div>
      <p className="mt-2 text-[11px] text-[#737373]">Approved below the {percent(threshold)} cut-off (black marker)</p>
    </div>
  );
}
