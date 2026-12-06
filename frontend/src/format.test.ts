import { describe, expect, it } from "vitest";
import { formatHour, formatLongDate, formatMw, formatPercent, headline, riskLevel } from "./format";

describe("riskLevel", () => {
  it("uses the same thresholds as the API", () => {
    expect(riskLevel(0.05)).toBe("low");
    expect(riskLevel(0.2)).toBe("medium");
    expect(riskLevel(0.49)).toBe("medium");
    expect(riskLevel(0.5)).toBe("high");
  });

  it("maps to a plain-language headline", () => {
    expect(headline(0.9)).toBe("Yes, likely");
    expect(headline(0.01)).toBe("Probably not");
  });
});

describe("formatting", () => {
  it("formats megawatts and handles missing values", () => {
    expect(formatMw(22925.6)).toMatch(/^22.926 MW$/);
    expect(formatMw(null)).toBe("–");
  });

  it("formats probabilities as whole percentages", () => {
    expect(formatPercent(0.0258)).toBe("3%");
  });

  it("formats dates and hours without shifting timezones", () => {
    expect(formatLongDate("2026-12-07")).toContain("7 December 2026");
    expect(formatHour("2026-12-07T18:00:00")).toBe("18:00");
  });
});
