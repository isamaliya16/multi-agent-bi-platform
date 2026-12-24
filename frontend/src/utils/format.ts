export const num = (v: unknown) =>
  typeof v === "number" ? v.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : v == null ? "–" : String(v);
export const when = (v?: string | null) => (v ? new Date(v).toLocaleString() : "–");
export const label = (v: string) => v.replace(/_/g, " ");
export const ACTIVE = ["queued", "running"];
