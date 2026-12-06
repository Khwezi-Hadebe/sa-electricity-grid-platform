// Small pure helpers, kept separate from components so they are easy to test.

export type RiskLevel = "low" | "medium" | "high";

/** Same thresholds as the API's answer text: >= 50% likely, >= 20% possible. */
export function riskLevel(probability: number): RiskLevel {
  if (probability >= 0.5) return "high";
  if (probability >= 0.2) return "medium";
  return "low";
}

export function headline(probability: number): string {
  return { high: "Yes, likely", medium: "Maybe", low: "Probably not" }[riskLevel(probability)];
}

export function formatMw(value: number | null): string {
  if (value === null) return "–";
  return `${Math.round(value).toLocaleString("en-ZA")} MW`;
}

export function formatPercent(probability: number): string {
  return `${Math.round(probability * 100)}%`;
}

/** "2026-12-07" -> "Monday 7 December 2026" (dates are SAST calendar days). */
export function formatLongDate(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString("en-ZA", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

/** "2026-12-07T18:00:00" -> "18:00" without timezone conversion. */
export function formatHour(isoDateTime: string): string {
  return isoDateTime.slice(11, 16);
}
