import { useRef, useState } from "react";
import Papa from "papaparse";
import { Download, Upload } from "lucide-react";

import { api, setAuthToken } from "../api";
import { DEFAULT_APPLICATION, SCORING_FIELDS, percent } from "../creditFeatures";
import { Badge } from "../components/ui/Badge";
import { EmptyState } from "../components/ui/EmptyState";
import { MetricCard } from "../components/ui/MetricCard";
import { PageHeader } from "../components/ui/PageHeader";

const MAX_ROWS = 100;
const sampleRows = [
  DEFAULT_APPLICATION,
  { ...DEFAULT_APPLICATION, checking_status: "A11", credit_history: "A34", savings_status: "A61", employment: "A72", credit_amount: 9000, duration: 36, installment_rate: 4 },
];

function downloadCsv(filename, rows) {
  const blob = new Blob([Papa.unparse(rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

// A flat, spreadsheet-friendly version of the API rows.
function exportRows(rows) {
  return rows.map((row) =>
    row.error
      ? { row: row.row, final_decision: "invalid", problem: Object.entries(row.field_errors || {}).map(([field, msgs]) => `${field}: ${[].concat(msgs).join(", ")}`).join("; ") }
      : { ...row, needs_review: row.needs_review ? "yes" : "no" }
  );
}

export default function BatchPredict() {
  const fileInputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [rowCount, setRowCount] = useState(0);
  const [dragOver, setDragOver] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);

  const reject = (message) => {
    setUploadError(message);
    setFile(null);
    setRowCount(0);
  };

  const handleFile = (selected) => {
    if (!selected) return;
    setResults(null);
    Papa.parse(selected, {
      header: true,
      skipEmptyLines: true,
      complete: ({ data }) => {
        const rows = data.filter((row) => Object.values(row).some((value) => String(value || "").trim()));
        const missing = SCORING_FIELDS.filter((name) => !(name in (rows[0] || {})));
        if (!rows.length) return reject("The file has no rows.");
        if (missing.length) return reject(`Missing required columns: ${missing.join(", ")}`);
        if (rows.length > MAX_ROWS) return reject(`At most ${MAX_ROWS} applicants per batch.`);
        setUploadError("");
        setFile(selected);
        setRowCount(rows.length);
      },
      error: () => reject("Could not read this CSV file."),
    });
  };

  const run = async () => {
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);
    setLoading(true);
    setResults(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await api.post("/ml/batch", formData, { headers: { "Content-Type": "multipart/form-data" } });
      setResults(data);
      setUploadError("");
    } catch (error) {
      setUploadError(error.response?.data?.error || "Batch scoring failed.");
    } finally {
      setLoading(false);
    }
  };

  const summary = results?.summary;

  return (
    <div>
      <PageHeader title="Batch scoring" subtitle="Score up to 100 applicants from a CSV. Batch results are not saved." />

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: 20, marginBottom: 24 }}>
        <div className="ci-panel">
          <p className="ci-section-title">How it works</p>
          <div style={{ marginTop: 16, display: "grid", gap: 12 }}>
            {["Download the template", "Fill one applicant per row, using the same codes", "Upload it to score with both models"].map((step, index) => (
              <div key={step} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ width: 24, height: 24, borderRadius: "50%", background: "#EAF0FD", color: "#2554C7", display: "inline-flex", alignItems: "center", justifyContent: "center", fontSize: 12, fontWeight: 600 }}>{index + 1}</span>
                <span style={{ fontSize: 13, color: "#111111" }}>{step}</span>
              </div>
            ))}
          </div>
          <p style={{ fontSize: 12, color: "#737373", marginTop: 14 }}>Required columns: {SCORING_FIELDS.join(", ")}. Age, personal_status and foreign_worker are optional and never affect the score.</p>
          <button className="ci-button-secondary" style={{ marginTop: 16 }} onClick={() => downloadCsv("creditiq-batch-template.csv", sampleRows)}>
            <Download size={15} />Download template
          </button>
        </div>

        <div className="ci-panel">
          <p className="ci-section-title">Upload CSV</p>
          <div
            onDragOver={(event) => { event.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(event) => { event.preventDefault(); setDragOver(false); handleFile(event.dataTransfer.files?.[0]); }}
            onClick={() => fileInputRef.current?.click()}
            style={{ border: `2px dashed ${dragOver ? "#2554C7" : "#D4D4D4"}`, borderRadius: 10, padding: "36px 20px", textAlign: "center", cursor: "pointer", background: dragOver ? "#EAF0FD" : "white", marginTop: 16, marginBottom: 16 }}
          >
            <div style={{ display: "flex", justifyContent: "center" }}><Upload size={28} color={dragOver ? "#2554C7" : "#737373"} /></div>
            <p style={{ fontSize: 13, color: "#737373", margin: "10px 0 4px" }}>Drag a CSV here or click to browse</p>
            <p style={{ fontSize: 11, color: "#737373", margin: 0 }}>Up to {MAX_ROWS} rows</p>
            <input ref={fileInputRef} type="file" accept=".csv" style={{ display: "none" }} onChange={(event) => handleFile(event.target.files?.[0])} />
          </div>
          {file && <div style={{ background: "#EEF6EE", border: "1px solid #BFE2C2", borderRadius: 7, padding: "8px 12px", marginBottom: 14, fontSize: 12, color: "#15803D", fontWeight: 500 }}>{file.name}: {rowCount} applicants ready</div>}
          {uploadError && <div role="alert" style={{ background: "#FBECEB", border: "1px solid #F3C6C3", borderRadius: 7, padding: "8px 12px", marginBottom: 14, fontSize: 12, color: "#B91C1C", fontWeight: 500 }}>{uploadError}</div>}
          <button onClick={run} disabled={!file || loading} className="ci-button" style={{ opacity: !file || loading ? 0.6 : 1 }}>
            {loading ? `Scoring ${rowCount} applicants...` : "Score applicants"}
          </button>
        </div>
      </div>

      {results ? (
        <div className="ci-panel">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
            <p className="ci-section-title">Results: {summary.total} applicants</p>
            <button className="ci-button-secondary" onClick={() => downloadCsv("creditiq-batch-results.csv", exportRows(results.results))}>Export CSV</button>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: 12, marginBottom: 20 }}>
            <MetricCard label="Approved" value={summary.approved} valueColor="#15803D" accent="#1F9D45" />
            <MetricCard label="Rejected" value={summary.rejected} valueColor="#B91C1C" accent="#DC2626" />
            <MetricCard label="Flagged for review" value={summary.needs_review} sub="Models disagree" accent="#D97706" />
            <MetricCard label="Models agree" value={percent(summary.agreement_rate)} accent="#2554C7" />
            {summary.invalid > 0 && <MetricCard label="Invalid rows" value={summary.invalid} valueColor="#B45309" accent="#D97706" />}
          </div>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ background: "#FFFCF7", borderBottom: "1px solid #E5E5E5" }}>
                  {["Row", "LR", "LR risk", "RF", "RF risk", "Decision", "Review", "Biggest factor"].map((header) => (
                    <th key={header} style={{ fontSize: 11, fontWeight: 500, textTransform: "uppercase", letterSpacing: "0.05em", color: "#737373", padding: "8px 12px", textAlign: "left" }}>{header}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {results.results.map((row) => row.error ? (
                  <tr key={row.row} style={{ borderBottom: "1px solid #F7F5F0" }}>
                    <td style={{ fontSize: 12, fontFamily: "var(--font-mono)", padding: "8px 12px", color: "#737373" }}>#{row.row}</td>
                    <td colSpan={7} style={{ padding: "8px 12px" }}>
                      <Badge status="danger">Invalid</Badge>
                      <span style={{ marginLeft: 8, fontSize: 12, color: "#A32D2D" }}>
                        {Object.entries(row.field_errors || {}).map(([field, msgs]) => `${field}: ${[].concat(msgs).join(", ")}`).join(" | ")}
                      </span>
                    </td>
                  </tr>
                ) : (
                  <tr key={row.row} style={{ borderBottom: "1px solid #F7F5F0" }}>
                    <td style={{ fontSize: 12, fontFamily: "var(--font-mono)", padding: "8px 12px", color: "#737373" }}>#{row.row}</td>
                    <td style={{ padding: "8px 12px" }}><Badge status={row.lr_decision}>{row.lr_decision}</Badge></td>
                    <td style={{ fontSize: 12, fontFamily: "var(--font-mono)", padding: "8px 12px", color: "#737373" }}>{percent(row.lr_bad_probability, 1)}</td>
                    <td style={{ padding: "8px 12px" }}><Badge status={row.rf_decision}>{row.rf_decision}</Badge></td>
                    <td style={{ fontSize: 12, fontFamily: "var(--font-mono)", padding: "8px 12px", color: "#737373" }}>{percent(row.rf_bad_probability, 1)}</td>
                    <td style={{ padding: "8px 12px" }}><Badge status={row.final_decision}>{row.final_decision}</Badge></td>
                    <td style={{ padding: "8px 12px" }}>{row.needs_review ? <Badge status="warning">Review</Badge> : <span style={{ color: "#737373" }}>-</span>}</td>
                    <td style={{ fontSize: 12, color: "#737373", padding: "8px 12px" }}>{row.top_factor}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="ci-panel"><EmptyState icon={Upload} title="No results yet" subtitle="Upload a CSV and score it to see the table here." /></div>
      )}
    </div>
  );
}
