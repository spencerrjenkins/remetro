// Data contracts for the static bundle written by `remetro export` (src/remetro/export.py),
// plus resilient loading (timeouts, retries, no cached failures) and runtime validation:
// the bundle is produced by another program and may be stale, partial or hand-edited, so
// every file is checked before the UI trusts it.

export interface Station {
  id: string;
  name: string;
  lon: number;
  lat: number;
  kind: string;
  entries: number;
}

export type Align = "tunnel" | "elevated" | "at_grade";

export interface Line {
  id: string;
  name: string;
  description: string;
  color: string;
  existing: boolean;
  mode: string;
  /** operator / system id, where the region has several */
  system: string | null;
  /** GTFS route ids (prefixed) merged into this line */
  routes: string[];
  stations: string[];
  coords: [number, number][];
  seg_time_s: number[];
  /** km and alignment type per segment; empty in older bundles */
  seg_km: number[];
  seg_align: (Align | null)[];
  km: number;
  headway_peak_min: number | null;
  headway_offpeak_min: number | null;
  boardings: number;
  peak_hour_max_load: number;
  peak_hour_capacity: number;
  max_vc: number | null;
  seg_load: number[][] | null;
}

export interface Incremental {
  comparator: string;
  weekday_trips: number;
  capex_musd: number;
  om_musd_per_year: number;
  annualized_cost_musd: number;
  usd_per_new_trip: number | null;
  user_benefit_musd_per_year?: number;
  net_benefit_musd_per_year?: number;
  bcr?: number | null;
  /** cheaper than the comparator and more beneficial: ratios are undefined, the alternative dominates */
  dominates_comparator?: boolean;
  /** committed project (capital already spent or contracted): no BCR is reported */
  capital_sunk?: boolean;
  transit_dependent_trips?: number;
  cig?: {
    project_boardings_per_weekday: number;
    weighted_project_boardings: number;
    transit_dependent_weight: number;
    annualized_cost_per_project_boarding_usd: number | null;
  };
}

export interface PhaseStage {
  stage: number;
  line: string | null;
  name?: string;
  benefit_musd_yr: number;
  capex_musd: number;
  weekday_trips: number;
}

export interface Summary {
  weekday_trips?: number;
  weekday_trips_ci90?: [number, number];
  user_benefit?: { surplus_hours_per_weekday: number; musd_per_year: number; value_of_time_usd_per_hour: number };
  transit_dependent_trips?: number;
  incremental?: Incremental;
  phasing?: PhaseStage[];
  transfers_per_trip?: number;
  rail_commute_share?: number;
  low_wage_share_of_rail_commuters?: number;
  low_wage_share_of_all_commuters?: number;
  n_lines?: number;
  n_stations?: number;
  coverage?: Record<string, number>;
  cost?: {
    route_km: number;
    new_route_km: number;
    km_by_align: Record<string, number>;
    trains: number;
    cars: number;
    capex_p50_musd: number;
    om_musd_per_year: number;
    capex_mc?: { raw: Record<string, number>; with_optimism_bias_p50: number; with_optimism_bias_p80: number };
    capex_full_replacement_musd?: number;
    /** capital recovery factor: share of capital charged per year */
    crf?: number;
    usd_per_trip_full_cost?: number;
  };
  accessibility?: Record<string, any>;
}

export interface Network {
  name: string;
  title: string;
  /** technology of the new lines (of the region's designs, for baselines) */
  mode: string;
  design: { scenario: string; objective?: string; algorithm: string; seed: number; budget_musd: number; objective_value?: number } | null;
  stations: Station[];
  lines: Line[];
  transfer_links: { a: string; b: string; walk_m: number }[];
  summary: Summary;
}

export interface NetIndex {
  id: string;
  title: string;
  kind: "baseline" | "expansion" | "greenfield";
  mode?: string;
  budget_musd?: number | null;
  new_route_km?: number | null;
  weekday_trips: number | null;
  capex_p50_musd: number | null;
  route_km: number | null;
  user_benefit_musd_yr?: number | null;
  capex_full_replacement_musd?: number | null;
  om_musd_yr?: number | null;
  jobs_45_all?: number | null;
  incremental?: Incremental | null;
}

/** Real-time vehicle feed (configs/<region>.yaml `live.feeds`). */
export interface LiveFeed {
  id: string;
  name: string;
  kind: "gtfs_rt" | "bart_etd";
  url: string;
  key_param: string | null;
  /** key the agency publishes for everyone; other keys are the visitor's own */
  public_key: string | null;
  key_url: string | null;
  id_prefix: string;
  /** false when the server sends no CORS header, so a browser cannot read it directly */
  cors: boolean;
}

export interface RegionInfo {
  id: string;
  name: string;
  /** name of the region's existing rail system, e.g. "Metrorail" or "BART" */
  metro_name: string;
  center: [number, number] | null;
  bounds: [[number, number], [number, number]] | null;
  validation_labels: { od: string | null; station_counts: string[] };
  timezone: string;
  live: LiveFeed[];
}

export interface Roles {
  /** network key of the existing system */
  existing: string;
  /** network key of the existing system plus committed projects (may equal `existing`) */
  committed: string;
}

export interface Meta {
  generated_utc: string;
  region: RegionInfo;
  roles: Roles;
  networks: NetIndex[];
  model: { beta: Record<string, number>; beta_sd: Record<string, number>; scale_trips: number; fit: Record<string, any> };
  assumptions: Record<string, any>;
  sources: { description: string; license: string; url: string }[];
}

export interface UniverseEdge {
  u: number;
  v: number;
  km: number;
  time_s: number;
  align: Align;
  existing: boolean;
  water_km: number;
  [alt: `alt_${string}`]: [Align, number] | undefined;
}

/** Built track by station pair ("A|B", A < B), running A → B. */
export type TrackGeometry = Record<string, [number, number][]>;

export interface Universe {
  stations: { id: string; name: string; lon: number; lat: number; kind: string }[];
  edges: UniverseEdge[];
  mode?: string;
  unit_cost_musd_per_km: Record<string, number>;
  /** other technologies: unit costs by alignment; their alignment and time are `alt_<mode>` on the edge */
  alternatives?: Record<string, Record<string, number>>;
  water_premium_musd_per_km: number;
}

// ------------------------------------------------------------------ validation
export class DataError extends Error {
  constructor(
    message: string,
    readonly file: string,
  ) {
    super(`${file}: ${message}`);
    this.name = "DataError";
  }
}

const isObj = (x: unknown): x is Record<string, any> => typeof x === "object" && x !== null && !Array.isArray(x);
const num = (x: unknown): number | null => (typeof x === "number" && Number.isFinite(x) ? x : null);
const str = (x: unknown, d = ""): string => (typeof x === "string" ? x : x == null ? d : String(x));

const lonLat = (x: unknown): [number, number] | null =>
  Array.isArray(x) && x.length === 2 && num(x[0]) != null && num(x[1]) != null && Math.abs(x[0]) <= 180 && Math.abs(x[1]) <= 90 ? [x[0], x[1]] : null;

const isTimeZone = (tz: string): boolean => {
  try {
    new Intl.DateTimeFormat("en-US", { timeZone: tz });
    return true;
  } catch {
    return false;
  }
};

/** Keep only well-formed https feeds: the URL is fetched with the visitor's key. */
export function validateFeeds(x: unknown): LiveFeed[] {
  if (!Array.isArray(x)) return [];
  return x
    .filter((f: any) => isObj(f) && typeof f.id === "string" && ["gtfs_rt", "bart_etd"].includes(f.kind) && /^https:\/\//.test(str(f.url)))
    .map((f: any) => ({
      id: f.id,
      name: str(f.name, f.id),
      kind: f.kind,
      url: f.url,
      key_param: typeof f.key_param === "string" ? f.key_param : null,
      public_key: typeof f.public_key === "string" ? f.public_key : null,
      key_url: /^https:\/\//.test(str(f.key_url)) ? f.key_url : null,
      id_prefix: str(f.id_prefix),
      cors: f.cors !== false,
    }));
}

/** Check geometry.json: every entry a polyline of at least two lon/lat pairs. */
export function validateGeometry(x: unknown): TrackGeometry {
  const out: TrackGeometry = {};
  if (!isObj(x)) return out;
  for (const [k, v] of Object.entries(x)) if (k.includes("|") && Array.isArray(v) && v.length > 1 && v.every((p) => lonLat(p))) out[k] = v as [number, number][];
  return out;
}

/** Lenient region block: older bundles carry only {id, name}. */
export function validateRegion(x: unknown): RegionInfo {
  const r = isObj(x) ? x : {};
  const id = str(r.id);
  const sw = Array.isArray(r.bounds) ? lonLat(r.bounds[0]) : null;
  const ne = Array.isArray(r.bounds) ? lonLat(r.bounds[1]) : null;
  const vl = isObj(r.validation_labels) ? r.validation_labels : {};
  return {
    id,
    name: str(r.name, id),
    // legacy DC bundles predate metro_name
    metro_name: str(r.metro_name, id === "dc" ? "Metrorail" : "Metro") || "Metro",
    center: lonLat(r.center),
    bounds: sw && ne && sw[0] <= ne[0] && sw[1] <= ne[1] ? [sw, ne] : null,
    validation_labels: {
      od: typeof vl.od === "string" && vl.od ? vl.od : null,
      station_counts: Array.isArray(vl.station_counts) ? vl.station_counts.filter((s: unknown): s is string => typeof s === "string" && s !== "") : [],
    },
    timezone: isTimeZone(str(r.timezone)) && r.timezone ? r.timezone : "America/New_York",
    live: validateFeeds(r.live),
  };
}

/** Which networks are the existing and committed systems. Falls back for bundles without `roles`. */
export function resolveRoles(x: unknown, networks: { id: string; kind: string }[], regionId = ""): Roles {
  const ids = networks.map((n) => n.id);
  const r = isObj(x) ? x : {};
  if (typeof r.existing === "string" && ids.includes(r.existing)) {
    return { existing: r.existing, committed: typeof r.committed === "string" && ids.includes(r.committed) ? r.committed : r.existing };
  }
  // legacy DC bundles (written before roles existed)
  if ((regionId === "dc" || regionId === "") && ids.includes("wmata")) return { existing: "wmata", committed: ids.includes("wmata_purple") ? "wmata_purple" : "wmata" };
  const base = networks.filter((n) => n.kind === "baseline").map((n) => n.id);
  const existing = base[0] ?? ids[0];
  return { existing, committed: base[1] ?? existing };
}

/** Check and normalize meta.json. Throws DataError when the bundle is unusable. */
export function validateMeta(x: unknown, file = "meta.json"): Meta {
  if (!isObj(x)) throw new DataError("not a JSON object", file);
  if (!Array.isArray(x.networks) || x.networks.length === 0) throw new DataError("lists no networks", file);
  const networks = x.networks.filter((n: any) => isObj(n) && typeof n.id === "string" && /^[\w-]+$/.test(n.id));
  if (!networks.length) throw new DataError("no network has a valid id", file);
  const model = isObj(x.model) ? x.model : {};
  const region = validateRegion(x.region);
  const nets: NetIndex[] = networks.map((n: any) => ({ ...n, kind: ["baseline", "expansion", "greenfield"].includes(n.kind) ? n.kind : "expansion" }));
  return {
    generated_utc: str(x.generated_utc, "unknown"),
    region,
    roles: resolveRoles(x.roles, nets, region.id),
    networks: nets,
    model: { beta: isObj(model.beta) ? model.beta : {}, beta_sd: isObj(model.beta_sd) ? model.beta_sd : {}, scale_trips: num(model.scale_trips) ?? 1, fit: isObj(model.fit) ? model.fit : {} },
    assumptions: isObj(x.assumptions) ? x.assumptions : {},
    sources: Array.isArray(x.sources) ? (x.sources.filter(isObj) as Meta["sources"]) : [],
  };
}

/** Check and normalize one network bundle; drops malformed stations/lines instead of crashing. */
export function validateNetwork(x: unknown, file: string): Network {
  if (!isObj(x)) throw new DataError("not a JSON object", file);
  if (!Array.isArray(x.stations) || !Array.isArray(x.lines)) throw new DataError("missing stations or lines", file);
  const stations: Station[] = x.stations
    .filter((s: any) => isObj(s) && typeof s.id === "string" && num(s.lon) != null && num(s.lat) != null)
    .map((s: any) => ({ id: s.id, name: str(s.name, s.id), lon: s.lon, lat: s.lat, kind: str(s.kind, "existing"), entries: num(s.entries) ?? 0 }));
  const ids = new Set(stations.map((s) => s.id));
  const lines: Line[] = x.lines
    .filter((l: any) => isObj(l) && Array.isArray(l.stations) && l.stations.length >= 2 && l.stations.every((s: any) => ids.has(s)))
    .map((l: any) => ({
      ...l,
      id: str(l.id),
      name: str(l.name, str(l.id)),
      description: str(l.description),
      color: /^#[0-9a-f]{3,8}$/i.test(l.color ?? "") ? l.color : "#666666",
      existing: Boolean(l.existing),
      mode: str(l.mode, "heavy_rail"),
      system: typeof l.system === "string" ? l.system : null,
      routes: Array.isArray(l.routes) ? l.routes.map((r: any) => str(r)) : [str(l.id)],
      coords: Array.isArray(l.coords) ? l.coords.filter((c: any) => Array.isArray(c) && num(c[0]) != null && num(c[1]) != null) : [],
      seg_time_s: Array.isArray(l.seg_time_s) ? l.seg_time_s.map((t: any) => num(t) ?? 120) : [],
      seg_km: Array.isArray(l.seg_km) ? l.seg_km.map((t: any) => num(t) ?? 0) : [],
      seg_align: Array.isArray(l.seg_align) ? l.seg_align.map((t: any) => (["tunnel", "elevated", "at_grade"].includes(t) ? t : null)) : [],
      km: num(l.km) ?? 0,
      headway_peak_min: num(l.headway_peak_min),
      headway_offpeak_min: num(l.headway_offpeak_min),
      boardings: num(l.boardings) ?? 0,
      peak_hour_max_load: num(l.peak_hour_max_load) ?? 0,
      peak_hour_capacity: num(l.peak_hour_capacity) ?? 0,
      max_vc: num(l.max_vc),
      seg_load: Array.isArray(l.seg_load) && l.seg_load.length === 2 ? l.seg_load : null,
    }));
  if (!stations.length) throw new DataError("has no valid stations", file);
  return {
    name: str(x.name),
    title: str(x.title, str(x.name)),
    mode: str(x.mode, "heavy_rail"),
    design: isObj(x.design) ? (x.design as Network["design"]) : null,
    stations,
    lines,
    transfer_links: Array.isArray(x.transfer_links) ? x.transfer_links.filter((t: any) => isObj(t) && ids.has(t.a) && ids.has(t.b)) : [],
    summary: isObj(x.summary) ? x.summary : {},
  };
}

// ---------------------------------------------------------------------- regions
export interface RegionEntry {
  id: string;
  name: string;
  metro_name: string | null;
}
export interface RegionIndex {
  default: string;
  regions: RegionEntry[];
}

const FALLBACK_REGIONS: RegionIndex = { default: "dc", regions: [{ id: "dc", name: "Washington, DC", metro_name: "Metrorail" }] };
const REGION_ID = /^[\w-]+$/;

/** Check and normalize regions.json; anything unusable falls back to the single DC region. */
export function validateRegions(x: unknown): RegionIndex {
  if (!isObj(x) || !Array.isArray(x.regions)) return FALLBACK_REGIONS;
  const regions: RegionEntry[] = x.regions
    .filter((r: any) => isObj(r) && typeof r.id === "string" && REGION_ID.test(r.id))
    .map((r: any) => ({ id: r.id, name: str(r.name, r.id), metro_name: typeof r.metro_name === "string" ? r.metro_name : null }));
  if (!regions.length) return FALLBACK_REGIONS;
  const def = typeof x.default === "string" && regions.some((r) => r.id === x.default) ? x.default : regions[0].id;
  return { default: def, regions };
}

/** Region requested in the URL hash (`#region=bayarea&a=...`), if any. */
export function regionFromHash(hash: string = typeof location !== "undefined" ? location.hash : ""): string | null {
  const r = new URLSearchParams(hash.replace(/^#/, "")).get("region");
  return r && REGION_ID.test(r) ? r : null;
}

/** Pick the region to show: the URL's, if listed, else the index default. */
export function pickRegion(index: RegionIndex, requested: string | null): string {
  return requested && index.regions.some((r) => r.id === requested) ? requested : index.default;
}

const root = `${import.meta.env.BASE_URL}data/`;
let region = FALLBACK_REGIONS.default;
/** Region whose bundle `load` reads from. */
export const currentRegion = () => region;
/** Switch the bundle that `load` reads from (clears the cache). */
export function setRegion(id: string): void {
  if (!REGION_ID.test(id)) throw new DataError("invalid region id", id);
  if (id !== region) cache.clear();
  region = id;
}

/** Read regions.json (optional: a missing or broken index means the single DC region),
 *  select the region named in the URL hash or the default, and point `load` at it. */
export async function initRegion(): Promise<{ index: RegionIndex; region: string }> {
  let index = FALLBACK_REGIONS;
  try {
    const r = await fetch(`${root}regions.json`);
    if (r.ok) index = validateRegions(JSON.parse(await r.text()));
  } catch {
    // no index: single-region bundle
  }
  const id = pickRegion(index, regionFromHash());
  setRegion(id);
  return { index, region: id };
}

const cache = new Map<string, Promise<any>>();
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function fetchJson(path: string, { timeoutMs = 20000, retries = 2 } = {}): Promise<unknown> {
  let last: unknown;
  for (let attempt = 0; attempt <= retries; attempt++) {
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), timeoutMs);
    try {
      const r = await fetch(`${root}${region}/${path}`, { signal: ctl.signal });
      if (r.status === 404) throw new DataError("not found in the data bundle (run `remetro export`)", path);
      if (!r.ok) throw new DataError(`HTTP ${r.status}`, path);
      const text = await r.text();
      try {
        return JSON.parse(text);
      } catch {
        throw new DataError("is not valid JSON", path);
      }
    } catch (e) {
      last = e;
      // 404 and malformed files will not fix themselves; retry only transient failures
      if (e instanceof DataError && !/HTTP 5\d\d/.test(e.message)) throw e;
      if (attempt < retries) await sleep(400 * 2 ** attempt);
    } finally {
      clearTimeout(timer);
    }
  }
  if (last instanceof DOMException && last.name === "AbortError") throw new DataError("timed out", path);
  throw last instanceof Error ? last : new DataError(String(last), path);
}

/** Load (and cache) a bundle file. Failed loads are evicted so a retry refetches. */
export function load<T>(path: string, validate?: (x: unknown, file: string) => T): Promise<T> {
  const key = `${region}/${path}`;
  if (!cache.has(key)) {
    const p = fetchJson(path).then((x) => (validate ? validate(x, path) : (x as T)));
    p.catch(() => cache.delete(key));
    cache.set(key, p);
  }
  return cache.get(key)!;
}

export const loadMeta = () => load<Meta>("meta.json", validateMeta);
export const loadGeometry = () => load<TrackGeometry>("geometry.json", validateGeometry);
export const loadNetwork = (id: string) => {
  if (!/^[\w-]+$/.test(id)) return Promise.reject(new DataError("invalid network id", id));
  return load<Network>(`networks/${id}.json`, validateNetwork);
};

// ------------------------------------------------------------------ formatting
const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const ok = (x?: number | null): x is number => x != null && Number.isFinite(x);
export const fmt = {
  int: (x?: number | null) => (!ok(x) ? "—" : nf0.format(x)),
  one: (x?: number | null) => (!ok(x) ? "—" : nf1.format(x)),
  two: (x?: number | null) => (!ok(x) ? "—" : x.toFixed(2)),
  k: (x?: number | null) =>
    !ok(x)
      ? "—"
      : Math.abs(x) >= 1e6
        ? `${nf1.format(x / 1e6)}M`
        : Math.abs(x) >= 1e4
          ? `${nf0.format(x / 1e3)}k`
          : x !== 0 && Math.abs(x) < 1
            ? String(Number(x.toPrecision(2)))
            : nf0.format(x),
  pct: (x?: number | null, d = 1) => (!ok(x) ? "—" : `${(x * 100).toFixed(d)}%`),
  busd: (musd?: number | null) => (!ok(musd) ? "—" : Math.abs(musd) >= 1000 ? `${musd < 0 ? "−" : ""}$${nf1.format(Math.abs(musd) / 1000)}B` : `${musd < 0 ? "−" : ""}$${nf0.format(Math.abs(musd))}M`),
  musdYr: (musd?: number | null) => (!ok(musd) ? "—" : `${fmt.busd(musd)}/yr`),
  usd: (x?: number | null) => (!ok(x) ? "—" : `$${(Math.abs(x) >= 100 ? nf0 : nf1).format(x)}`),
  /** "every 7.5 min"; services less frequent than hourly read as hours */
  headway: (m?: number | null) => (!ok(m) ? "no data" : m >= 90 ? `every ${nf1.format(m / 60)} h` : `every ${nf1.format(m)} min`),
  min: (s: number) => `${Math.round(s / 60)} min`,
};

export function esc(s: string): string {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

export function announce(msg: string): void {
  const el = document.getElementById("live");
  if (!el) return;
  el.textContent = "";
  requestAnimationFrame(() => (el.textContent = msg));
}

/** Population-weighted empirical CDF: share of residents with value ≤ x, sampled at `xs`. */
export function weightedCdf(values: number[], weights: number[], xs: number[]): number[] {
  const idx = values.map((_, i) => i).filter((i) => Number.isFinite(values[i]) && weights[i] > 0);
  idx.sort((a, b) => values[a] - values[b]);
  const tot = idx.reduce((s, i) => s + weights[i], 0) || 1;
  const out: number[] = [];
  let j = 0;
  let acc = 0;
  for (const x of xs) {
    while (j < idx.length && values[idx[j]] <= x) acc += weights[idx[j++]];
    out.push(acc / tot);
  }
  return out;
}
