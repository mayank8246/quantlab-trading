import { describe, expect, it } from "vitest";
import { money, num, pct, tone } from "@/lib/utils";

describe("formatters", () => {
  it("formats percentages and handles missing values", () => {
    expect(pct(0.1234)).toBe("12.34%");
    expect(pct(null)).toBe("n/a");
    expect(pct(Number.NaN)).toBe("n/a");
  });
  it("formats numbers and INR money", () => {
    expect(num(1234.5)).toBe("1,234.50");
    expect(money(1000000)).toContain("10,00,000");
    expect(money(undefined)).toBe("n/a");
  });
  it("tones by sign", () => {
    expect(tone(1)).toBe("text-up");
    expect(tone(-1)).toBe("text-down");
    expect(tone(0)).toBe("");
  });
});
