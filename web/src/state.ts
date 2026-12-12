// App state and the few helpers every pane needs.  One module-level context instead of a
// framework: panes read `ctx.S` and re-render when main.ts changes it.

import { prettyName as pretty, type Increment, type NetDiff } from "./compare";
import { DataError, esc, type Line, type Meta, type Network, type Station, type TrackGeometry, type Universe } from "./data";
import type { MapApi } from "./map";

export interface State {
  meta: Meta;
  /** what you would have anyway */
  base: Network;
  /** what is being evaluated; null = look at the baseline alone */
  prop: Network | null;
  diff: NetDiff;
  inc: Increment | null;
  geom: TrackGeometry;
  zones: GeoJSON.FeatureCollection | null;
  universe: Universe | null;
  tab: string;
  /** section of the Method tab */
  method: string;
  tripFrom: string | null;
  tripTo: string | null;
}

export const ctx = {} as {
  S: State;
  M: MapApi;
  setPair(base: string, prop: string | null): void;
  selectTab(tab: string, method?: string): void;
  /** Select a line of the network shown: its whole route on the map, its card, or neither. */
  selectLine(line: Line | null, opts?: { card?: boolean; fit?: boolean }): void;
};

export const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
export const CAT = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)", "var(--s7)", "var(--s8)"];
export const ALGO: Record<string, string> = { random: "Random", greedy: "Greedy", sa: "Sim. annealing", alns: "ALNS", mmas: "MAX–MIN ant", ga: "Genetic", nsga2: "NSGA-II" };
export const GROUPS: Record<string, string> = { all: "All residents", low_income: "Low-income residents", minority: "People of color", zero_vehicle_hh: "Households without a car" };

export const prettyName = (id: string) => pretty(id, ctx.S.meta);
/** The network the map draws: the proposal, or the baseline when there is none. */
export const shown = (): Network => ctx.S.prop ?? ctx.S.base;
export const stationOf = (id: string, net: Network = shown()): Station | undefined => net.stations.find((s) => s.id === id);
export const ends = (l: Line, net: Network): string => `${stationOf(l.stations[0], net)?.name ?? ""} – ${stationOf(l.stations[l.stations.length - 1], net)?.name ?? ""}`;
/** A change that is neither better nor worse in itself (money). */
export const signed = (d: number, f: (x: number) => string): string => (d === 0 ? f(0) : `${d > 0 ? "+" : "−"}${f(Math.abs(d))}`);

/** Better / worse marker for a change: arrow for direction, colour for what it means to riders. */
export function change(d: number | null | undefined, f: (x: number) => string, good: 1 | -1 | 0): string {
  if (d == null || !Number.isFinite(d)) return "—";
  if (f(Math.abs(d)) === f(0)) return `<span class="muted">no change</span>`;
  const cls = good === 0 ? "" : d > 0 === good > 0 ? "good" : "bad";
  const word = good === 0 ? "" : cls === "good" ? " (better)" : " (worse)";
  return `<span class="chg ${cls}">${d > 0 ? "▲" : "▼"} ${signed(d, f)}<span class="visually-hidden">${word}</span></span>`;
}

export const skeleton = () => `<div class="skeleton" aria-hidden="true"><i></i><i></i><i></i></div>`;

export function errorCard(el: HTMLElement, e: unknown, retry?: () => void) {
  console.error(e);
  const msg = e instanceof Error ? e.message : String(e);
  el.innerHTML = `<div class="error-card" role="alert"><h2>Something went wrong here</h2><p class="small">${esc(msg)}</p>${
    e instanceof DataError ? `<p class="small muted">The data bundle may be incomplete. Rebuild it with <code>remetro export</code>.</p>` : ""
  }${retry ? `<button class="btn" type="button">Try again</button>` : ""}</div>`;
  el.querySelector("button")?.addEventListener("click", () => retry?.());
}
