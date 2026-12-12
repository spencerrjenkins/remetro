// Simulated trains: the timetable implied by a network's own parameters (segment times and
// peak / off-peak headways), optionally bent to conditions measured on the live trains.

import type { Line } from "./data";
import type { Dir, LinePath } from "./track";

// The weekday the model describes.  Headways are the networks' own; the hours are round
// numbers for U.S. rail systems, not any agency's timetable.
export const DAY_START = 5 * 3600;
export const DAY_END = 24 * 3600;
export const PEAKS: [number, number][] = [
  [6 * 3600, 9 * 3600],
  [15.5 * 3600, 18.5 * 3600],
];
export const isPeak = (t: number): boolean => PEAKS.some(([a, b]) => t >= a && t < b);

/** Minutes between trains on a line at `t` (seconds after midnight); null when it is closed. */
export function headwayAt(l: Line, t: number): number | null {
  if (t < DAY_START || t >= DAY_END) return null;
  const h = isPeak(t) ? (l.headway_peak_min ?? l.headway_offpeak_min) : (l.headway_offpeak_min ?? l.headway_peak_min);
  return h && h > 0 ? h : 10;
}

/** How today differs from the timetable, learned from lines that report live positions. */
export interface Conditions {
  /** running speed ÷ scheduled speed */
  pace: number;
  /** trains in service ÷ trains the timetable implies */
  service: number;
}
export const ON_PLAN: Conditions = { pace: 1, service: 1 };

const hash = (s: string) => {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return ((h >>> 0) % 997) / 997;
};

const cache = new WeakMap<Line, Map<string, number[]>>();
/** Departure times (s) from one end for the whole day. */
export function departures(l: Line, dir: Dir, service = 1): number[] {
  const k = `${dir}:${service.toFixed(2)}`;
  let m = cache.get(l);
  if (!m) cache.set(l, (m = new Map()));
  let out = m.get(k);
  if (!out) {
    out = [];
    let t = DAY_START + hash(`${l.id}${dir}`) * (headwayAt(l, DAY_START) ?? 10) * 60;
    while (t < DAY_END) {
      out.push(t);
      t += ((headwayAt(l, t) ?? 10) * 60) / service;
    }
    m.set(k, out);
  }
  return out;
}

export interface Train {
  key: string;
  dir: Dir;
  /** scheduled seconds since leaving the terminus */
  x: number;
}

/** Every train of a line on the road at `t` (seconds after midnight, may be fractional). */
export function trainsAt(p: LinePath, t: number, c: Conditions = ON_PLAN): Train[] {
  const out: Train[] = [];
  for (const dir of [1, -1] as const) {
    const dep = departures(p.line, dir, c.service);
    for (const now of t < DAY_START ? [t, t + 86400] : [t]) // last trains run past midnight
      for (let i = 0; i < dep.length; i++) {
        const x = (now - dep[i]) * c.pace;
        if (x >= 0 && x <= p.runS) out.push({ key: `${p.line.id}:${dir}:${i}`, dir, x });
      }
  }
  return out;
}

/** Trains on the part of a line its live feed does not cover (an extension that is not built).
 *  The real trains are stepped forward and backward at the line's headway, so one that leaves
 *  the feed at the old terminus appears to carry on, and arrivals come in at the same spacing.
 *  `covered` is the live part in scheduled seconds from the first station. */
export function fillUncovered(p: LinePath, live: Train[], covered: [number, number], headwayS: number): Train[] {
  const out: Train[] = [];
  const [c0, c1] = covered;
  const eps = 30;
  for (const dir of [1, -1] as const) {
    // in travel coordinates the feed covers [lo, hi]
    const lo = dir === 1 ? c0 : p.runS - c1;
    const hi = dir === 1 ? c1 : p.runS - c0;
    const xs = live.filter((t) => t.dir === dir).map((t) => t.x);
    if (!xs.length || headwayS <= 0) continue;
    const last = Math.min(...xs);
    const first = Math.max(...xs);
    for (let x = last - headwayS; x >= 0; x -= headwayS) if (x < lo - eps) out.push({ key: `${p.line.id}:${dir}:b${Math.round((last - x) / headwayS)}`, dir, x });
    for (let x = first + headwayS; x <= p.runS; x += headwayS) if (x > hi + eps) out.push({ key: `${p.line.id}:${dir}:a${Math.round((x - first) / headwayS)}`, dir, x });
  }
  return out;
}

/** Seconds after local midnight, and whether it is a weekday, in the region's time zone. */
export function localClock(tz: string, now = Date.now()): { t: number; weekday: boolean } {
  const parts = new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", weekday: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }).formatToParts(now);
  const g = (k: string) => parts.find((p) => p.type === k)?.value ?? "0";
  return { t: Number(g("hour")) * 3600 + Number(g("minute")) * 60 + Number(g("second")) + (now % 1000) / 1000, weekday: !/Sat|Sun/.test(g("weekday")) };
}

export const clockText = (t: number): string => {
  const m = Math.floor((((t % 86400) + 86400) % 86400) / 60);
  const h = Math.floor(m / 60);
  return `${h % 12 || 12}:${String(m % 60).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`;
};
