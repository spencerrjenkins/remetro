// Data contracts for the static bundle written by `remetro export` (src/remetro/export.py).

export interface Station {
  id: string;
  name: string;
  lon: number;
  lat: number;
  kind: string;
  entries: number;
}

export interface Line {
  id: string;
  name: string;
  description: string;
  color: string;
  existing: boolean;
  mode: string;
  stations: string[];
  coords: [number, number][];
  seg_time_s: number[];
  km: number;
  headway_peak_min: number | null;
  headway_offpeak_min: number | null;
  boardings: number;
  peak_hour_max_load: number;
  peak_hour_capacity: number;
  max_vc: number | null;
  seg_load: number[][] | null;
}

export interface Summary {
  weekday_trips?: number;
  weekday_trips_ci90?: [number, number];
  incremental?: {
    comparator: string;
    weekday_trips: number;
    capex_musd: number;
    om_musd_per_year: number;
    annualized_cost_musd: number;
    usd_per_new_trip: number | null;
  };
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
    usd_per_trip_full_cost?: number;
  };
  accessibility?: Record<string, any>;
}

export interface Network {
  name: string;
  title: string;
  design: { scenario: string; algorithm: string; seed: number; budget_musd: number } | null;
  stations: Station[];
  lines: Line[];
  transfer_links: { a: string; b: string; walk_m: number }[];
  summary: Summary;
}

export interface NetIndex {
  id: string;
  title: string;
  kind: "baseline" | "expansion" | "greenfield";
  weekday_trips: number | null;
  capex_p50_musd: number | null;
  route_km: number | null;
}

export interface Meta {
  generated_utc: string;
  region: { id: string; name: string };
  networks: NetIndex[];
  model: { beta: Record<string, number>; beta_sd: Record<string, number>; scale_trips: number; fit: Record<string, any> };
  assumptions: Record<string, number>;
  sources: { description: string; license: string; url: string }[];
}

export interface Universe {
  stations: { id: string; name: string; lon: number; lat: number; kind: string }[];
  edges: { u: number; v: number; km: number; time_s: number; align: "tunnel" | "elevated" | "at_grade"; existing: boolean; water_km: number }[];
  unit_cost_musd_per_km: Record<string, number>;
  water_premium_musd_per_km: number;
}

const base = `${import.meta.env.BASE_URL}data/`;
const cache = new Map<string, Promise<any>>();

export function load<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    cache.set(
      path,
      fetch(base + path).then((r) => {
        if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
        return r.json();
      }),
    );
  }
  return cache.get(path)!;
}

export const loadNetwork = (id: string) => load<Network>(`networks/${id}.json`);

// ------------------------------------------------------------------ formatting
const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
export const fmt = {
  int: (x?: number | null) => (x == null || !isFinite(x) ? "—" : nf0.format(x)),
  one: (x?: number | null) => (x == null || !isFinite(x) ? "—" : nf1.format(x)),
  k: (x?: number | null) => (x == null || !isFinite(x) ? "—" : x >= 1e6 ? `${nf1.format(x / 1e6)}M` : x >= 1e4 ? `${nf0.format(x / 1e3)}k` : nf0.format(x)),
  pct: (x?: number | null, d = 1) => (x == null || !isFinite(x) ? "—" : `${(x * 100).toFixed(d)}%`),
  busd: (musd?: number | null) => (musd == null || !isFinite(musd) ? "—" : musd >= 1000 ? `$${nf1.format(musd / 1000)}B` : `$${nf0.format(musd)}M`),
  usd: (x?: number | null) => (x == null || !isFinite(x) ? "—" : `$${nf1.format(x)}`),
  min: (s: number) => `${Math.round(s / 60)} min`,
};

export function esc(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

export function announce(msg: string): void {
  const el = document.getElementById("live")!;
  el.textContent = "";
  requestAnimationFrame(() => (el.textContent = msg));
}
