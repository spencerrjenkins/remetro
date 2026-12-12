import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { accessChange, defaultPair, diffNetworks, increment, indexIncrement, kmByAlign, pairFromHash, prettyName, segKey, sortPlans, splitTrack, verdict } from "../src/compare";
import { validateMeta, validateNetwork, type Meta } from "../src/data";

const st = (ids: string) => [...ids].map((id, i) => ({ id, name: `${id} St`, lon: i / 100, lat: 0 }));
const line = (id: string, s: string, extra = {}) => ({ id, name: id, stations: [...s], existing: !/^N/.test(id), headway_peak_min: 10, seg_km: [...s].slice(1).map(() => 2), seg_align: [...s].slice(1).map(() => "elevated"), ...extra });
const net = (name: string, lines: any[], summary: any = {}) => validateNetwork({ name, stations: st("ABCDEFG"), lines, summary }, "t");

const meta: Meta = validateMeta({
  region: { id: "x", name: "X", metro_name: "Metro" },
  roles: { existing: "now", committed: "soon" },
  assumptions: { annualization_days: 300, design_mode: "light_rail" },
  networks: [
    { id: "now", kind: "baseline", title: "Now" },
    { id: "soon", kind: "baseline", title: "Soon" },
    { id: "expansion_2B", kind: "expansion", mode: "light_rail", budget_musd: 2000 },
    { id: "expansion_5B", kind: "expansion", mode: "light_rail", budget_musd: 5000 },
    { id: "expansion_10B", kind: "expansion", mode: "light_rail", budget_musd: 10000 },
    { id: "expansion_10B_tripsobj", kind: "expansion", mode: "light_rail", budget_musd: 10000 },
    { id: "expansion_metro_10B", kind: "expansion", mode: "heavy_rail", budget_musd: 10000 },
    { id: "greenfield", kind: "greenfield" },
  ],
});

describe("diffNetworks", () => {
  const base = net("soon", [line("R", "ABC"), line("G", "BD"), line("N1", "EF")]);
  it("classifies every line and every segment", () => {
    const prop = net("p", [line("R", "ABCD"), line("G", "BD"), line("N1", "FG")]);
    const d = diffNetworks(base, prop);
    const by = Object.fromEntries(d.lines.map((l) => [`${(l.prop ?? l.base)!.stations.join("")}`, l.status]));
    // N1 is a fresh label in every design: EF is gone, FG is new, not "N1 rerouted"
    expect(by).toEqual({ ABCD: "changed", BD: "same", FG: "added", EF: "removed" });
    expect([...d.newSegs].sort()).toEqual(["C|D", "F|G"]);
    expect([...d.goneSegs]).toEqual(["E|F"]);
    expect([...d.newStations]).toEqual(["G"]);
    expect(d.lines[0].changes[0]).toContain("1 more station");
  });
  it("matches a design's line by route even when it is reversed or relabelled", () => {
    const d = diffNetworks(base, net("p", [line("R", "CBA"), line("N7", "FE")]));
    expect(d.lines.map((l) => l.status)).toEqual(["same", "same", "removed"]);
  });
  it("reports a headway change as a change", () => {
    const d = diffNetworks(base, net("p", [line("R", "ABC", { headway_peak_min: 5 })]));
    expect(d.lines[0].status).toBe("changed");
    expect(d.lines[0].changes[0]).toBe("peak trains every 5 min instead of 10 min");
  });
  it("without a proposal everything is unchanged", () => {
    const d = diffNetworks(base, null);
    expect(d.lines.every((l) => l.status === "same")).toBe(true);
    expect(d.newSegs.size + d.goneSegs.size).toBe(0);
  });
  it("treats a metro beside a trolley as separate track where technologies cannot share", () => {
    const lrt = net("x", [line("R", "ABC", { mode: "light_rail" })]);
    const metro = net("y", [line("R", "ABC", { mode: "light_rail" }), line("N1", "ABC", { mode: "heavy_rail" })]);
    const d = diffNetworks(lrt, metro, true);
    expect(d.lines.map((l) => l.status)).toEqual(["same", "added"]);
    expect(kmByAlign(metro, d.newSegs, d.track)).toEqual({ elevated: 4 });
    expect(diffNetworks(lrt, metro).newSegs.size).toBe(0); // shared track allowed
    expect(diffNetworks(metro, lrt, true).goneSegs.size).toBe(0); // the trolley still runs there
  });
  it("counts shared new track once", () => {
    const prop = net("p", [line("N1", "ABG"), line("N2", "CBG")]);
    const d = diffNetworks(base, prop);
    expect(kmByAlign(prop, d.newSegs)).toEqual({ elevated: 2 }); // B–G, used by both
  });
});

it("lists plans by technology and price, not alphabetically", () => {
  const m: Meta = structuredClone(meta);
  m.networks.reverse();
  sortPlans(m);
  expect(m.networks.filter((n) => !n.id.endsWith("_tripsobj") && n.kind === "expansion").map((n) => n.id)).toEqual(["expansion_2B", "expansion_5B", "expansion_10B", "expansion_metro_10B"]);
  expect(m.networks.at(-1)!.id).toBe("greenfield");
});

describe("increment (proposal − baseline)", () => {
  const s = (trips: number, ub: number, om: number, capex: number, full = 9000) => ({ weekday_trips: trips, user_benefit: { musd_per_year: ub }, cost: { om_musd_per_year: om, capex_p50_musd: capex, capex_full_replacement_musd: full, crf: 0.07 } });
  // an existing network is costed at replacement value, which is not new spending
  const now = net("now", [line("R", "ABC")], s(1000, 50, 100, 9000));
  const soon = net("soon", [line("R", "ABC")], s(1100, 52, 110, 0));
  const exp = net("expansion_5B", [line("R", "ABC")], s(2100, 80, 150, 5000, 14000));
  it("charges new works only and gives the ratio", () => {
    const i = increment(soon, exp, meta);
    expect([i.trips, i.benefit, i.om, i.capital]).toEqual([1000, 28, 40, 5000]);
    expect(i.annualCost).toBeCloseTo(390);
    expect(i.bcr).toBeCloseTo(28 / 390);
    expect(i.usdPerTrip).toBeCloseTo(390e6 / (1000 * 300));
  });
  it("is exactly antisymmetric, so swapping the roles flips every sign", () => {
    const a = increment(soon, exp, meta);
    const b = increment(exp, soon, meta);
    for (const k of ["trips", "benefit", "om", "capital", "annualCost"] as const) expect(b[k]).toBeCloseTo(-a[k]!);
    expect(b.bcr).toBeNull();
  });
  it("gives no ratio for projects already under way", () => {
    const i = increment(now, soon, meta);
    expect(i.capital).toBe(0);
    expect(i.sunk).toBe(true);
    expect(i.bcr).toBeNull();
  });
  it("compares a redesign at whole-system prices", () => {
    const g = net("greenfield", [line("N1", "ABG")], s(3000, 90, 80, 7000, 7000));
    const i = increment(now, g, meta);
    expect(i.capital).toBe(-2000);
    expect(i.dominates).toBe(true);
    expect(i.bcr).toBeNull();
  });
  it("the index gives the same answer as the full networks", () => {
    const b = { id: "soon", weekday_trips: 1100, user_benefit_musd_yr: 52, om_musd_yr: 110, capex_p50_musd: 0 } as any;
    const n = { id: "expansion_5B", weekday_trips: 2100, user_benefit_musd_yr: 80, om_musd_yr: 150, capex_p50_musd: 5000 } as any;
    expect(indexIncrement(b, n, meta, 0.07).bcr).toBeCloseTo(28 / 390);
  });
  it("puts the result into words in the right direction", () => {
    const v = verdict(increment(soon, exp, meta), "today", "the plan", false);
    expect(v).toContain("1,000 more weekday trips (+91%)");
    expect(v).toContain("$5B to build and $40M a year more to run");
    expect(v).toContain("7¢ for every dollar");
    expect(verdict(increment(exp, soon, meta), "the plan", "today", false)).toContain("fewer weekday trips");
  });
});

// The app recomputes increments in the browser; for every published design they must equal the
// figures of `remetro evaluate`.
describe.each(["dc", "bayarea", "sandiego"])("published results: %s", (r) => {
  const dir = new URL(`../public/data/${r}/`, import.meta.url);
  const has = existsSync(new URL("meta.json", dir));
  it.skipIf(!has)("increments match the Python evaluation", () => {
    const read = (f: string) => JSON.parse(readFileSync(new URL(f, dir), "utf8"));
    const m = validateMeta(read("meta.json"));
    const nets = new Map(m.networks.map((n) => [n.id, validateNetwork(read(`networks/${n.id}.json`), n.id)]));
    let checked = 0;
    for (const n of nets.values()) {
      const inc = n.summary.incremental;
      if (!inc) continue;
      const i = increment(nets.get(inc.comparator)!, n, m);
      expect(i.trips).toBeCloseTo(inc.weekday_trips, 4);
      expect(i.capital).toBeCloseTo(inc.capex_musd, 4);
      expect(i.annualCost).toBeCloseTo(inc.annualized_cost_musd, 4);
      expect(i.benefit).toBeCloseTo(inc.user_benefit_musd_per_year!, 4);
      if (inc.bcr == null) expect(i.bcr).toBeNull();
      else expect(i.bcr).toBeCloseTo(inc.bcr, 6);
      if (n.name.startsWith("expansion")) {
        const d = diffNetworks(nets.get(m.roles.committed) ?? nets.get(m.roles.existing)!, n, splitTrack(m));
        const km = Object.values(kmByAlign(n, d.newSegs, d.track)).reduce((x, y) => x + y, 0);
        expect(Math.abs(km - m.networks.find((x) => x.id === n.name)!.new_route_km!)).toBeLessThan(0.6);
      }
      checked++;
    }
    expect(checked).toBeGreaterThan(5);
  });
});

describe("choosing networks", () => {
  it("opens with the do-nothing network against the middle plan of the region's own technology", () => {
    expect(defaultPair(meta)).toEqual({ base: "soon", prop: "expansion_5B" });
  });
  it("reads new links and turns old links the right way round", () => {
    const p = (s: string) => pairFromHash(new URLSearchParams(s), meta);
    expect(p("base=now&with=expansion_2B")).toEqual({ base: "now", prop: "expansion_2B" });
    expect(p("base=now&with=")).toEqual({ base: "now", prop: null });
    expect(p("a=expansion_2B&b=now")).toEqual({ base: "now", prop: "expansion_2B" });
    expect(p("a=now&b=")).toEqual({ base: "now", prop: null });
    expect(p("base=now&with=now").prop).toBeNull();
    expect(p("base=evil&with=nope").base).toBe("soon");
  });
  it("names the technology where the region's designs differ in it", () => {
    expect(prettyName("expansion_5B", meta)).toBe("Light rail expansion, $5B");
    expect(prettyName("expansion_metro_10B", meta)).toBe("Heavy-rail metro expansion, $10B");
    expect(prettyName("now", meta)).toBe("Metro today");
    const one = { ...meta, networks: meta.networks.filter((n) => n.mode !== "heavy_rail") };
    expect(prettyName("expansion_5B", one)).toBe("Expansion, $5B");
  });
});

it("accessChange weights by residents and ignores small moves", () => {
  const f = (pop: number, a: number, b: number) => ({ type: "Feature" as const, geometry: null as any, properties: { pop, acc45_x: a, acc45_y: b } });
  const c = accessChange({ type: "FeatureCollection", features: [f(50, 0, 5000), f(30, 9000, 9500), f(20, 9000, 1000)] }, "x", "y")!;
  expect([c.gain, c.same, c.lose]).toEqual([0.5, 0.3, 0.2]);
});
it("segKey ignores direction", () => expect(segKey("b", "a")).toBe(segKey("a", "b")));
