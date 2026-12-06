// Bars show how much each application field moved the default-risk score (SHAP).
// `impact` is signed: positive raises the risk (toward rejection), negative lowers it.
// The label column shrinks in narrow cards so the bars keep enough room.
const LABEL_WIDTH = "clamp(96px, 34%, 160px)";

export function SHAPChart({ features = [], title }) {
  if (!features.length) return null;
  const max = Math.max(...features.map((feature) => Math.abs(Number(feature.impact) || 0)), 0.01);
  return (
    <div>
      {title && <p style={{ fontSize: 10, fontWeight: 500, textTransform: "uppercase", letterSpacing: "0.06em", color: "#737373", marginBottom: 10 }}>{title}</p>}
      <div style={{ display: "flex", gap: 8, fontSize: 10, color: "#737373", marginBottom: 6 }} aria-hidden="true">
        <span style={{ width: LABEL_WIDTH, flexShrink: 0 }} />
        <div style={{ flex: 1, display: "flex", justifyContent: "space-between", whiteSpace: "nowrap" }}>
          <span>← lowers</span>
          <span>raises →</span>
        </div>
        <span style={{ width: 40, flexShrink: 0 }} />
      </div>
      {features.slice(0, 5).map((feature, index) => {
        const impact = Number(feature.impact) || 0;
        const raisesRisk = feature.direction ? feature.direction === "negative" : impact > 0;
        const width = (Math.abs(impact) / max) * 44;
        const color = raisesRisk ? "#DC2626" : "#1F9D45";
        const textColor = raisesRisk ? "#DC2626" : "#15803D"; // darker green so small numbers stay readable
        return (
          <div key={`${feature.feature}-${index}`} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <span style={{ width: LABEL_WIDTH, fontSize: 12, color: "#737373", textAlign: "right", flexShrink: 0, lineHeight: 1.25 }} title={feature.label || feature.feature}>
              {feature.label || feature.feature}
            </span>
            <div style={{ flex: 1, height: 16, position: "relative", display: "flex", alignItems: "center" }}>
              <div style={{ position: "absolute", left: "50%", top: 0, bottom: 0, width: 1, background: "#E5E5E5" }} />
              <div style={{ position: "absolute", height: 10, borderRadius: 2, background: color, width: `${width}%`, ...(raisesRisk ? { left: "50%" } : { right: "50%" }) }} />
            </div>
            <span style={{ width: 40, fontSize: 11, textAlign: "right", flexShrink: 0, color: textColor, fontWeight: 600, fontFamily: "var(--font-mono)" }}>
              {raisesRisk ? "+" : "-"}{Math.abs(impact).toFixed(2)}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export default SHAPChart;
