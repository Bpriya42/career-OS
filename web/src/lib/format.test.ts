import { describe, expect, it } from "vitest";
import { ago, dayShort, fresh, minutes, money } from "@shared/format";

const NOW = new Date("2026-11-05T12:00:00Z");

describe("money", () => {
  it("uses 2 decimals, and 4 under one cent", () => {
    expect(money(0.3)).toBe("$0.30");
    expect(money(0)).toBe("$0.00");
    expect(money(12)).toBe("$12.00");
    expect(money(0.0042)).toBe("$0.0042");
    expect(money(0.01)).toBe("$0.01");
  });
});

describe("ago", () => {
  it("says Never for null", () => {
    expect(ago(null, NOW)).toBe("Never");
    expect(ago(undefined, NOW)).toBe("Never");
  });
  it("counts minutes, hours and days", () => {
    expect(ago("2026-11-05T11:59:40Z", NOW)).toBe("just now");
    expect(ago("2026-11-05T11:15:00Z", NOW)).toBe("45 min ago");
    expect(ago("2026-11-05T09:00:00Z", NOW)).toBe("3 h ago");
    expect(ago("2026-11-04T09:00:00Z", NOW)).toBe("1 day ago");
    expect(ago("2026-11-03T11:00:00Z", NOW)).toBe("2 days ago");
  });
});

describe("dayShort", () => {
  it("formats a local day", () => {
    expect(dayShort("2026-11-10")).toBe("Tue 10 Nov");
  });
  it("returns empty text for nonsense", () => {
    expect(dayShort("nope")).toBe("");
  });
});

describe("minutes", () => {
  it("writes about N minutes", () => {
    expect(minutes(25)).toBe("about 25 minutes");
    expect(minutes(1)).toBe("about 1 minute");
    expect(minutes(0)).toBe("about 1 minute");
  });
});

describe("fresh", () => {
  it("is true within the window", () => {
    expect(fresh("2026-11-05T01:00:00Z", 24, NOW)).toBe(true);
    expect(fresh("2026-11-03T12:00:00Z", 24, NOW)).toBe(false);
    expect(fresh("2026-11-03T12:00:00Z", 72, NOW)).toBe(true);
    expect(fresh(null, 24, NOW)).toBe(false);
  });
});
