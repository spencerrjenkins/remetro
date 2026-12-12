// Everything the app says about two networks, in one direction only: the *baseline* is what
// you would have anyway, the *proposal* is what is being evaluated, and every change is
// proposal − baseline.  Pure functions (no DOM), tested against the Python results.

import { fmt, type Line, type Meta, type NetIndex, type Network } from "./data";

// ------------------------------------------------------------------------ names
export const MODE_NAME: Record<string, string> = {
  heavy_rail: "Heavy-rail metro",
  light_rail: "Light rail",
  commuter_rail: "Commuter rail",
  hybrid_rail: "Diesel light rail",
  people_mover: "People mover",
};
export const ALIGN_NAME: Record<string, string> = { tunnel: "Tunnel", elevated: "Elevated", at_grade: "At ground level" };

/** A name a reader can act on: what kind of thing it is, and how much is spent. */
export function prettyName(id: string, meta: Meta): string {
  const { roles, region, networks } = meta;
  if (id === roles.existing) return `${region.metro_name} today`;
  const n = networks.find((x) => x.id === id);
  if (id === roles.committed) return `${region.metro_name} + projects under way`;
  const sfx = id.endsWith("_tripsobj") ? " (most riders)" : "";
  const core = id.replace(/_tripsobj$/, "");
  if (core === "greenfield") return `Start-from-scratch redesign${sfx}`;
  const m = core.match(/^expansion_(?:\w+_)?(\d+)B$/);
  if (m) {
    // name the technology only where the region's designs use more than one
    const modes = new Set(networks.filter((x) => x.kind === "expansion").map((x) => x.mode ?? ""));
    const what = modes.size > 1 ? `${MODE_NAME[n?.mode ?? ""] ?? "New"} expansion` : "Expansion";
    return `${what}, $${m[1]}B${sfx}`;
  }
  return n?.title || id;
}

/** What the app opens with: the do-nothing network against a mid-sized plan of the region's own technology. */
export function defaultPair(meta: Meta): { base: string; prop: string | null } {
  const ids = meta.networks.map((n) => n.id);
  const base = ids.includes(meta.roles.committed) ? meta.roles.committed : meta.roles.existing;
  const exp = meta.networks.filter((n) => n.kind === "expansion" && !n.id.endsWith("_tripsobj"));
  const mode = meta.assumptions.design_mode;
  const own = exp.filter((n) => !mode || !n.mode || n.mode === mode);
  const pool = (own.length ? own : exp).sort((a, b) => (a.budget_musd ?? a.capex_p50_musd ?? 0) - (b.budget_musd ?? b.capex_p50_musd ?? 0));
  const prop = pool[Math.floor((pool.length - 1) / 2)]?.id ?? ids.find((i) => i !== base) ?? null;
  return { base, prop: prop === base ? null : prop };
}

/** Reading order: today's network, then plans by technology (the region's own first) and price. */
export function sortPlans(meta: Meta): void {
  const kind = { baseline: 0, expansion: 1, greenfield: 2 } as Record<string, number>;
  const key = (n: NetIndex) => [kind[n.kind] ?? 3, n.mode && n.mode !== meta.assumptions.design_mode ? 1 : 0, n.kind === "expansion" ? (n.budget_musd ?? 0) : 0];
  meta.networks.sort((a, b) => key(a).map((v, i) => v - key(b)[i]).find((d) => d) ?? 0);
}

/** Networks named in the URL.  Links made before the baseline/proposal roles used `a` for the
 *  network shown and `b` for what it was measured against: the same pair, the other way round. */
export function pairFromHash(p: URLSearchParams, meta: Meta): { base: string; prop: string | null } {
  const ids = new Set(meta.networks.map((n) => n.id));
  const get = (k: string) => (ids.has(p.get(k) ?? "") ? p.get(k)! : null);
  const d = defaultPair(meta);
  if (p.has("base") || p.has("with")) {
    const base = get("base") ?? d.base;
    const prop = get("with");
    return { base, prop: prop && prop !== base ? prop : null };
  }
  const a = get("a");
  if (a) {
    const b = get("b");
    return b && b !== a ? { base: b, prop: a } : { base: a, prop: null };
  }
  return d;
}

// ------------------------------------------------------------------- network diff
export const segKey = (a: string, b: string): string => (a < b ? `${a}|${b}` : `${b}|${a}`);
export const lineSegs = (l: Line): string[] => l.stations.slice(1).map((s, i) => segKey(l.stations[i], s));

export type Status = "added" | "changed" | "same" | "removed";
export interface LineDiff {
  status: Status;
  base: Line | null;
  prop: Line | null;
  /** what is different, in words */
  changes: string[];
}
export interface NetDiff {
  lines: LineDiff[];
  /** station pairs joined by track only in the proposal / only in the baseline */
  /** (keys made by `track`) */
  newSegs: Set<string>;
  goneSegs: Set<string>;
  newStations: Set<string>;
  goneStations: Set<string>;
  /** the track a line uses between two stations; a metro beside a trolley is different track */
  track: (l: Line, seg: string) => string;
}

const seqKey = (l: Line) => {
  const f = l.stations.join(">");
  const r = [...l.stations].reverse().join(">");
  return `${l.mode ?? ""}:${f < r ? f : r}`;
};
/** Ids the optimizer hands out (N1, N2, …) are reused between designs and identify nothing. */
const isDesignId = (id: string) => /^N\d+$/.test(id);

/** Where technologies cannot share track (`share_track: same_mode`), the same two stations can be
 *  joined by two separate tracks. */
export const splitTrack = (meta: Meta): boolean => meta.assumptions.share_track === "same_mode";

export function diffNetworks(base: Network, prop: Network | null, splitByMode = false): NetDiff {
  const p = prop ?? base;
  const bySeq = new Map(base.lines.map((l) => [seqKey(l), l]));
  const byId = new Map(base.lines.filter((l) => !isDesignId(l.id)).map((l) => [l.id, l]));
  const used = new Set<Line>();
  const lines: LineDiff[] = p.lines.map((l) => {
    const b = (isDesignId(l.id) ? undefined : byId.get(l.id)) ?? bySeq.get(seqKey(l));
    if (!b || used.has(b)) return { status: "added", base: null, prop: l, changes: [] };
    used.add(b);
    const changes: string[] = [];
    if (seqKey(b) !== seqKey(l)) {
      const names = new Map(p.stations.map((s) => [s.id, s.name]));
      const was = new Set(b.stations);
      const now = new Set(l.stations);
      const add = l.stations.filter((s) => !was.has(s));
      const lost = b.stations.filter((s) => !now.has(s));
      if (add.length) changes.push(`${add.length} more station${add.length > 1 ? "s" : ""} (${add.slice(0, 3).map((s) => names.get(s) ?? s).join(", ")}${add.length > 3 ? ", …" : ""})`);
      if (lost.length) changes.push(`${lost.length} fewer station${lost.length > 1 ? "s" : ""}`);
      if (!changes.length) changes.push("different route");
    }
    const hb = b.headway_peak_min;
    const hp = l.headway_peak_min;
    if (hb != null && hp != null && Math.abs(hb - hp) > 0.05) changes.push(`peak trains ${fmt.headway(hp)} instead of ${fmt.headway(hb).replace("every ", "")}`);
    return { status: changes.length ? "changed" : "same", base: b, prop: l, changes };
  });
  for (const b of base.lines) if (!used.has(b)) lines.push({ status: "removed", base: b, prop: null, changes: [] });
  const track = (l: Line, seg: string) => (splitByMode ? `${seg}#${l.mode ?? ""}` : seg);
  const tracks = (n: Network) => new Set(n.lines.flatMap((l) => lineSegs(l).map((k) => track(l, k))));
  // dashed on the map only where nothing at all runs any more
  const bs = new Set(base.lines.flatMap(lineSegs));
  const ps = new Set(p.lines.flatMap(lineSegs));
  const bSt = new Set(base.lines.flatMap((l) => l.stations));
  const pSt = new Set(p.lines.flatMap((l) => l.stations));
  const minus = (x: Set<string>, y: Set<string>) => new Set([...x].filter((k) => !y.has(k)));
  return { lines, newSegs: minus(tracks(p), tracks(base)), goneSegs: minus(bs, ps), newStations: minus(pSt, bSt), goneStations: minus(bSt, pSt), track };
}

/** Km of track per alignment type, counting a segment shared by several lines once. */
export function kmByAlign(net: Network, only: Set<string>, track: NetDiff["track"] = (_l, k) => k): Record<string, number> {
  const out: Record<string, number> = {};
  const seen = new Set<string>();
  for (const l of net.lines)
    lineSegs(l).forEach((seg, i) => {
      const k = track(l, seg);
      if (!only.has(k) || seen.has(k)) return;
      seen.add(k);
      const a = l.seg_align[i] ?? "unknown";
      out[a] = (out[a] ?? 0) + (l.seg_km[i] ?? 0);
    });
  return out;
}

// --------------------------------------------------------------- value for money
export interface Increment {
  trips: number;
  trips0: number;
  benefit: number | null; // $M/yr
  om: number | null;
  capital: number | null; // $M
  annualCost: number | null; // capital × crf + O&M, $M/yr
  /** value to riders per dollar of annual cost; null when a ratio means nothing */
  bcr: number | null;
  usdPerTrip: number | null;
  /** capital already spent or contracted, so no ratio is given */
  sunk: boolean;
  /** better for riders and cheaper */
  dominates: boolean;
  notes: string[];
}

/** Proposal − baseline for any pair.  For a design and the network it was designed against
 *  this reproduces `remetro evaluate` (src/remetro/evaluate.py, add_incremental). */
export function increment(base: Network, prop: Network, meta: Meta): Increment {
  const { existing, committed } = meta.roles;
  const b = base.summary;
  const p = prop.summary;
  const isBase = (id: string) => id === existing || id === committed;
  const replace = (id: string) => id.startsWith("greenfield");
  const notes: string[] = [];
  const sub = (x?: number | null, y?: number | null) => (x == null || y == null ? null : x - y);
  let capital: number | null;
  if (replace(base.name) || replace(prop.name)) {
    // a replacement system has no sunk track: compare whole systems at today's prices
    capital = sub(p.cost?.capex_full_replacement_musd, b.cost?.capex_full_replacement_musd);
    if (replace(base.name) !== replace(prop.name)) notes.push("The redesign ignores the railway that exists, so capital here is the price of building each whole system new today. It is a thought experiment, not a project.");
  } else {
    const works = (n: Network) => (isBase(n.name) ? 0 : (n.summary.cost?.capex_p50_musd ?? null));
    capital = sub(works(prop), works(base));
    if (!isBase(prop.name) && !isBase(base.name)) notes.push("These two plans are alternatives. The change in cost is the difference between their prices, not the price of going from one to the other.");
    if (base.name === existing && committed !== existing && !isBase(prop.name)) notes.push("The proposal also includes projects already under way. Their riders are counted here but their cost is not, because it is already committed.");
  }
  const sunk = prop.name === committed && committed !== existing && base.name === existing;
  if (sunk) notes.push("These projects are under construction, so their capital is treated as already spent and no value-for-money ratio is given.");
  const trips = (p.weekday_trips ?? 0) - (b.weekday_trips ?? 0);
  const benefit = sub(p.user_benefit?.musd_per_year, b.user_benefit?.musd_per_year);
  const om = sub(p.cost?.om_musd_per_year, b.cost?.om_musd_per_year);
  const crf = p.cost?.crf ?? b.cost?.crf ?? null;
  const annualCost = capital != null && om != null && crf != null ? capital * crf + om : null;
  const days = Number(meta.assumptions.annualization_days) || 300;
  const ratios = annualCost != null && annualCost > 0 && !sunk;
  return {
    trips,
    trips0: b.weekday_trips ?? 0,
    benefit,
    om,
    capital,
    annualCost,
    bcr: ratios && benefit != null ? benefit / annualCost! : null,
    usdPerTrip: ratios && trips > 0 ? (annualCost! * 1e6) / (trips * days) : null,
    sunk,
    dominates: annualCost != null && annualCost <= 0 && benefit != null && benefit > 0,
    notes,
  };
}

/** The same comparison from the index alone (Designs tab: every network against one baseline). */
export function indexIncrement(base: NetIndex, n: NetIndex, meta: Meta, crf: number): { trips: number; benefit: number | null; capital: number | null; annualCost: number | null; bcr: number | null } {
  const asNet = (x: NetIndex) =>
    ({
      name: x.id,
      summary: {
        weekday_trips: x.weekday_trips ?? undefined,
        user_benefit: x.user_benefit_musd_yr == null ? undefined : { musd_per_year: x.user_benefit_musd_yr },
        cost: { crf, capex_p50_musd: x.capex_p50_musd, capex_full_replacement_musd: x.capex_full_replacement_musd, om_musd_per_year: x.om_musd_yr },
      },
    }) as unknown as Network;
  const { trips, benefit, capital, annualCost, bcr } = increment(asNet(base), asNet(n), meta);
  return { trips, benefit, capital, annualCost, bcr };
}

const cents = (bcr: number) => (bcr >= 1 ? `$${bcr.toFixed(2)}` : `${Math.max(0, Math.round(bcr * 100))}¢`);

/** One paragraph a reader can quote. */
export function verdict(inc: Increment, baseName: string, propName: string, replacement: boolean): string {
  const pct = inc.trips0 ? ` (${inc.trips >= 0 ? "+" : "−"}${Math.abs((inc.trips / inc.trips0) * 100).toFixed(Math.abs(inc.trips / inc.trips0) < 0.1 ? 1 : 0)}%)` : "";
  const more = inc.trips >= 0 ? "more" : "fewer";
  let s = `Compared with ${baseName}, ${propName} would carry about ${fmt.k(Math.abs(inc.trips))} ${more} weekday trips${pct}`;
  if (inc.benefit != null) s += inc.benefit >= 0 ? ` and make travel easier for riders by an amount worth ${fmt.busd(inc.benefit)} a year` : ` and make travel harder for riders by an amount worth ${fmt.busd(-inc.benefit)} a year`;
  s += ".";
  if (inc.capital != null && inc.om != null) {
    const run = inc.om >= 0 ? `${fmt.busd(inc.om)} a year more to run` : `${fmt.busd(-inc.om)} a year less to run`;
    if (inc.sunk) s += ` It costs ${run}.`;
    else if (replacement) s += ` Built new, the whole system would cost ${fmt.busd(Math.abs(inc.capital))} ${inc.capital >= 0 ? "more" : "less"} than the baseline, and ${run}.`;
    else if (inc.capital >= 0) s += ` It costs ${fmt.busd(inc.capital)} to build and ${run}.`;
    else s += ` It costs ${fmt.busd(-inc.capital)} less to build and ${run}.`;
  }
  if (inc.dominates) s += " Riders gain and the total cost falls.";
  else if (inc.bcr != null) s += inc.bcr >= 0 ? ` Riders get back ${cents(inc.bcr)} for every dollar spent.` : " Riders lose while costs rise.";
  return s;
}

// ------------------------------------------------------------------ access change
export interface AccessChange {
  gain: number;
  same: number;
  lose: number;
  people: number;
}
/** Share of residents whose 45-minute job reach rises / barely moves / falls by ≥ `min` jobs. */
export function accessChange(zones: GeoJSON.FeatureCollection, baseId: string, propId: string, min = 1000): AccessChange | null {
  let gain = 0;
  let same = 0;
  let lose = 0;
  for (const f of zones.features) {
    const p = f.properties ?? {};
    const a = p[`acc45_${baseId}`];
    const b = p[`acc45_${propId}`];
    const w = Number(p.pop) || 0;
    if (!Number.isFinite(a) || !Number.isFinite(b)) continue;
    if (b - a >= min) gain += w;
    else if (a - b >= min) lose += w;
    else same += w;
  }
  const people = gain + same + lose;
  return people ? { gain: gain / people, same: same / people, lose: lose / people, people } : null;
}
