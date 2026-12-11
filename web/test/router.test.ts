import { describe, expect, it } from "vitest";
import { validateNetwork } from "../src/data";
import { Router } from "../src/router";

// Two lines crossing at X:  A — X — B (line 1, 2 min/segment), C — X — D (line 2)
const net = validateNetwork(
  {
    name: "t",
    stations: ["A", "X", "B", "C", "D"].map((id, i) => ({ id, name: id, lon: i, lat: 0 })),
    lines: [
      { id: "1", name: "One", stations: ["A", "X", "B"], seg_time_s: [120, 120], headway_peak_min: 6, color: "#257de0" },
      { id: "2", name: "Two", stations: ["C", "X", "D"], seg_time_s: [180, 180], headway_peak_min: 10, color: "#f47230" },
    ],
  },
  "t",
);

describe("Router", () => {
  const r = new Router(net);
  it("finds a direct ride with the expected wait", () => {
    const j = r.plan("A", "B")!;
    expect(j.transfers).toBe(0);
    expect(j.minutes).toBeCloseTo(3 + 4, 5); // wait 6/2 + 2 segments × 2 min
  });
  it("counts a transfer and caps the wait", () => {
    const j = r.plan("A", "D")!;
    expect(j.transfers).toBe(1);
    expect(j.legs.map((l) => l.line)).toEqual(["One", "Two"]);
    expect(j.minutes).toBeCloseTo(3 + 2 + 5 + 3, 5);
  });
  it("returns null for the same station or unknown ids", () => {
    expect(r.plan("A", "A")).toBeNull();
    expect(r.plan("A", "nope")).toBeNull();
  });
  it("computes times to every station", () => {
    const t = r.timesFrom("A");
    expect(t.get("A")).toBe(0);
    expect(t.get("B")).toBeCloseTo(7, 5);
  });
});
