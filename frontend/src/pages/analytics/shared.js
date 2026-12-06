export const MODEL_COLORS = { lr: "#2563EB", rf: "#F97316", xgb: "#16A34A" };
export const SERVED_MODELS = ["lr", "rf"];

export const fixed = (value, digits = 3) => Number(value ?? 0).toFixed(digits);

export function roleOf(kind, champion) {
  if (kind === champion) return "Decides";
  if (SERVED_MODELS.includes(kind)) return "Cross-check";
  return "Benchmark only";
}
