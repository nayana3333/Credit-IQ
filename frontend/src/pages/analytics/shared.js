export const MODEL_COLORS = { lr: "#2563EB", rf: "#F97316", xgb: "#16A34A" };
// Darker shades of the same hues for text, so model names stay readable on white.
export const MODEL_TEXT_COLORS = { lr: "#1D4ED8", rf: "#C2410C", xgb: "#15803D" };
export const SERVED_MODELS = ["lr", "rf"];

export const fixed = (value, digits = 3) => Number(value ?? 0).toFixed(digits);

export function roleOf(kind, champion) {
  if (kind === champion) return "Decides";
  if (SERVED_MODELS.includes(kind)) return "Cross-check";
  return "Benchmark only";
}
